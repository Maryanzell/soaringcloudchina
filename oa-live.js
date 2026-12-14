/* ============================================================
 * 升云 OA · 实时数据层（oa-live.js）
 * ------------------------------------------------------------
 * 把 index.html 里「整份数据整行覆盖」的老同步（oa_state）
 * 升级为「一条记录一行 + Supabase Realtime 推送」。
 * 会话令牌由 SQL 函数 oa_session_start(工号, 密码) 签发，
 * SQL 侧只给 anon 角色开通「调用函数」权限，业务表一律 RLS 关闭直读。
 *
 * 页面只需要认一个出口：
 *   window.OALive.mode === 'live'    新表 + 实时
 *                      === 'legacy'  没建新表，退回原来的 oa_state 整行同步
 * 所有写操作都是「先本地、后云端」：断网时不丢操作，联网后自动补传。
 *
 * 依赖 index.html 里已有的签名：
 *   sbRest / oaClient / saveOA / cloudPushSoon / setOaView / oaToast
 *   oaMailArr / oaMailSyncUnread / refreshOaBadges / oaMeNo / oaCurrentVer
 *   以及全局 OA、staff、oaApprId、oaApprDateOf、renderChatBody、paneMsg
 * ============================================================ */
(function () {
    'use strict';

    /* ---------- 会话与状态 ---------- */
    let SID = '';
    try { SID = sessionStorage.getItem('oa-live-sid') || ''; } catch (e) {}
    let client = null;
    let channel = null;
    let booted = false;
    let bootedFor = '';
    let timer = null;
    let pollTimer = null;
    /* 广播唤醒通道：Realtime 的 WebSocket 带不上 x-oa-session 请求头，
       所以 postgres_changes 的 RLS 在订阅侧算出来是「无身份」→ 一条也收不到。
       改成「公共广播通道发 ping、本端带令牌 REST 拉一次」：payload 里不放任何内容，
       数据仍然走带 x-oa-session 的 REST，私聊该藏的照样藏着。 */
    let pingCh = null;
    let pingAt = 0;
    let flushing = false;

    const st = {
        mode: 'legacy',
        status: 'idle',
        msg: '未连接',
        lastSyncAt: 0
    };

    const TABLE_OF = { mail: 'oa_mails', approval: 'oa_approvals', todo: 'oa_todos', feed: 'oa_feeds', chat: 'oa_messages', group: 'oa_groups', ticket: 'oa_tickets', sched: 'oa_schedules' };
    const verOf = () => { try { return oaCurrentVer(); } catch (e) { return 'new'; } };
    const meNo = () => { try { return oaMeNo(); } catch (e) { return ''; } };
    const myName = () => (window.staff && window.staff.name) || '';
    const O = () => window.OA || {};
    const toast = t => { try { if (typeof oaToast === 'function') oaToast(t); } catch (e) {} };
    const save = () => { try { if (typeof saveOA === 'function') saveOA(); } catch (e) {} };
    const tonight = () => { const d = new Date(), p = n => String(n).padStart(2, '0'); return '今天 ' + p(d.getHours()) + ':' + p(d.getMinutes()); };
    const up = v => String(v == null ? '' : v).toUpperCase();
    const nowIso = () => new Date().toISOString();
    /* 增量拉取游标（每版一个）：存上次成功拉到的最晚 updated_at */
    const cursorKey = () => 'oa-live-cursor-' + verOf();
    const cursorGet = () => { try { return localStorage.getItem(cursorKey()) || ''; } catch (e) { return ''; } };
    const cursorSet = v => { try { if (v) localStorage.setItem(cursorKey(), v); } catch (e) {} };

    function sysMsg(text) {
        const box = document.getElementById('admOaSyncState');
        if (!box) return;
        const cls = st.status === 'online' ? 'on' : (st.status === 'error' || st.mode === 'legacy' ? 'err' : '');
        box.className = 'oa-cloud-flag ' + cls;
        box.innerHTML = '<i></i>' + String(text == null ? st.msg : text);
    }
    function setSid(sid) {
        SID = sid || '';
        try { if (SID) sessionStorage.setItem('oa-live-sid', SID); else sessionStorage.removeItem('oa-live-sid'); } catch (e) {}
    }
    async function rpc(fn, args) {
        const r = await sbRest('rpc/' + fn, { method: 'POST', body: JSON.stringify(args || {}) });
        if (!r.ok) throw new Error(r.status === 404 ? 'NO_TABLES' : ('接口 ' + fn + ' 返回 ' + r.status));
        return r.body;
    }

    /* ============================================================
     * 1. 启动：用当前登录态换会话令牌
     * ============================================================ */
    async function boot() {
        const no = meNo();
        if (!no) return st.mode;
        if (st.mode === 'live' && SID && bootedFor === no) return st.mode;
        bootedFor = no;
        booted = true;
        st.status = 'starting';
        try {
            const rows = await rpc('oa_session_start', {
                p_emp_no: no,
                p_pwd: (window.staff && window.staff.pwd) || '',
                p_session: SID || null
            });
            const row = (Array.isArray(rows) ? rows[0] : rows) || {};
            if (!row.session_id) {
                st.mode = 'legacy'; st.status = 'error';
                st.msg = '云端会话未开启（' + (row.err || '口令不符') + '），仅本机可写';
                return st.mode;
            }
            setSid(row.session_id);
            st.mode = 'live'; st.status = 'online'; st.msg = '实时通道：已连接';
            sysMsg();
            flushQueue();
            subscribe();
            try { OALive.startPolling(10000); } catch (e) {}
        } catch (e) {
            st.mode = 'legacy'; st.status = 'error';
            st.msg = String(e && e.message) === 'NO_TABLES'
                ? '未执行 supabase-oa-live.sql —— 现在是单机演示模式'
                : ('云端（旧同步）可用：' + ((e && e.message) || '网络异常'));
            sysMsg();
        }
        return st.mode;
    }

    /* ============================================================
     * 2. 订阅：postgres_changes，只收本版本（'new' / 'old'）的行，
     *    2008 的旧版数据永远不会插进 2026 的页面。
     * ============================================================ */
    async function subscribe() {
        if (st.mode !== 'live' || !SID) return;
        try {
            client = await oaClient();
            if (!client) return;
            if (channel) { try { client.removeChannel(channel); } catch (e) {} }
            const v = verOf();
            channel = client.channel('oa-live-' + v);
            ['oa_mails', 'oa_approvals', 'oa_todos', 'oa_feeds', 'oa_messages', 'oa_tickets', 'oa_groups', 'oa_schedules'].forEach(t =>
                channel.on('postgres_changes', { event: '*', schema: 'public', table: t, filter: 'ver=eq.' + v }, p => onRow(t, p)));
            channel.subscribe(s => {
                if (s === 'SUBSCRIBED') { st.msg = '实时通道：已连接'; sysMsg(); }
                else if (s === 'CHANNEL_ERROR' || s === 'TIMED_OUT') { st.msg = '实时通道中断，重连中（改动仍会保存）'; sysMsg(); }
            });
            /* 广播唤醒（真正起作用的那条路）：别人一写，我这边收到 ping 就拉一轮增量，
               所以「互发消息」在 1 秒内能看到，不用等 20 秒兜底轮询。 */
            if (pingCh) { try { client.removeChannel(pingCh); } catch (e) {} pingCh = null; }
            pingCh = client.channel('oa-ping-' + v);
            pingCh.on('broadcast', { event: 'tick' }, () => {
                const now = Date.now();
                if (now - pingAt < 600) return;
                pingAt = now;
                try { OALive.pullAll().catch(() => {}); } catch (e) {}
            });
            pingCh.subscribe();
        } catch (e) { st.msg = '实时订阅失败：' + ((e && e.message) || e); sysMsg(); }
    }

    function pingAll() {
        try {
            if (pingCh && pingCh.send) pingCh.send({ type: 'broadcast', event: 'tick', payload: { t: Date.now() } });
        } catch (e) {}
    }

    function onRow(table, p) {
        try {
            const ev = p.eventType, row = p.new || {}, old = p.old || {};
            let kind = '', view = '';
            if (table === 'oa_mails') { mergeMail(ev, row, old); kind = 'mail'; view = 'msg'; }
            else if (table === 'oa_approvals') { mergeApproval(ev, row, old); kind = 'approval'; view = 'approve'; }
            else if (table === 'oa_todos') { mergeTodo(ev, row, old); kind = 'todo'; view = 'todos'; }
            else if (table === 'oa_feeds') { mergeFeed(ev, row, old); kind = 'feed'; view = 'feed'; }
            else if (table === 'oa_messages') { mergeChat(ev, row, old); kind = 'chat'; view = 'contacts'; }
            else if (table === 'oa_tickets') { mergeTicket(ev, row, old); kind = 'ticket'; view = 'tickets'; }
            else if (table === 'oa_schedules') { mergeSched(ev, row, old); kind = 'sched'; view = 'calendar'; }
            else if (table === 'oa_groups') { mergeGroup(ev, row, old); kind = 'group'; view = 'contacts'; }
            save();
            if (kind === 'mail') {
                try { oaMailSyncUnread(); } catch (e) {}
                try { refreshOaBadges(); } catch (e) {}
            } else {
                try { refreshOaBadges(); } catch (e) {}
            }
            repaint(view);
        } catch (e) { /* 一条失败不影响其它 */ }
    }

    /* 只有「当前正在看的那一页」才重绘，避免打断输入 */
    function repaint(view) {
        const host = document.getElementById('view-oa');
        if (!host || !host.classList.contains('active')) return;
        const cur = O().view || '';
        if (!cur) return;
        if (cur === 'contacts' && view === 'chat') return;
        if (cur !== view) return;
        if (document.getElementById('oaSheet') && document.getElementById('oaSheet').classList.contains('open')) return;
        try {
            const el = document.getElementById('oaMainMsg');
            if (cur === 'msg' && el) {
                el.innerHTML = typeof paneMsg === 'function' ? paneMsg() : el.innerHTML;
                try { setOaView(cur); } catch (e) {}
                return;
            }
            setOaView(cur);
        } catch (e) {}
    }

    /* ============================================================
     * 3. 行 <-> 页面对象 的映射（字段名与 index.html 里完全一致）
     * ============================================================ */
    function idxOf(arr, id) {
        if (!Array.isArray(arr)) return -1;
        return arr.findIndex(x => x && String(x.id || '') === String(id));
    }

    /* ---- 邮件 ---- */
    function mailOfRow(r) {
        return {
            id: r.id, from: r.from_name || '', fromNo: up(r.from_no),
            to: (r.to_no || []).slice(), cc: (r.cc_no || []).slice(),
            subj: r.subj || '', body: r.body || '', time: r.time_text || '',
            files: r.files || [], draft: !!r.is_draft,
            broadcast: !!r.is_broadcast, withdrawn: !!r.is_withdrawn,
            read: (r.read_by || []).map(up), ext: true
        };
    }
    function mailToRow(m) {
        const to = (m.to || []).map(up);
        return {
            id: m.id, ver: verOf(), from_no: up(m.fromNo || meNo()), from_name: m.from || myName(),
            to_no: to.filter(x => x && x !== 'ALL'),
            is_broadcast: to.indexOf('ALL') >= 0,
            is_withdrawn: !!m.withdrawn,
            cc_no: m.cc || [], subj: m.subj || '', body: m.body || '',
            files: m.files || [], is_draft: !!m.draft, time_text: m.time || '',
            read_by: Array.isArray(m.read) ? m.read : [], updated_at: nowIso()
        };
    }
    function mergeMail(ev, r, old) {
        const list = oaMailArr();
        const id = ev === 'DELETE' ? old.id : r.id;
        const i = idxOf(list, id);
        if (ev === 'DELETE') { if (i >= 0) list.splice(i, 1); return; }
        /* 收件箱过滤：默认只收「发给我的 / 抄送我的 / 我发的 / 公告」。
           广播件（to_no 里没有 ALL）必须放行，否则全员公告谁都收不到。
           管理面板拉全量时传 { all: true } 跳过这层过滤。 */
        if (!(old && old.all)) {
            const row = r || {};
            const me = meNo();
            const mine = up(row.from_no) === me || !!row.is_broadcast
                || (Array.isArray(row.to_no) && row.to_no.map(up).indexOf(me) >= 0)
                || (Array.isArray(row.cc_no) && row.cc_no.map(up).indexOf(me) >= 0);
            if (!mine) return;
        }
        const rec = mailOfRow(r);
        if (i >= 0) {
            /* 保留本地「已读」「收/发件箱归属」等页面侧字段，只覆盖云端权威字段 */
            const keepRead = Array.isArray(list[i].read) ? list[i].read : [];
            list[i] = Object.assign(list[i], rec);
            list[i].read = Array.from(new Set(keepRead.map(up).concat(rec.read)));
        } else {
            list.unshift(rec);
        }
    }
    /* ---- 服务台工单 ---- */
    function ticketOfRow(r) {
        return {
            id: r.id, kind: r.kind || '', text: r.text || '', detail: r.detail || '',
            dept: r.dept || '', owner: r.owner || '', status: r.status || '待受理',
            byNo: up(r.by_no), by: r.by_name || '', createdAt: r.created_at_text || ''
        };
    }
    function ticketToRow(t) {
        return {
            id: t.id, ver: verOf(), kind: t.kind || '', text: t.text || '', detail: t.detail || '',
            dept: t.dept || '', owner: t.owner || '', status: t.status || '待受理',
            by_no: up(t.byNo || meNo()), by_name: t.by || myName(),
            created_at_text: t.createdAt || '', updated_at: nowIso()
        };
    }
    function mergeTicket(ev, r, old) {
        const oa = O();
        if (!Array.isArray(oa.tickets)) oa.tickets = [];
        const id = ev === 'DELETE' ? old.id : r.id;
        const i = idxOf(oa.tickets, id);
        if (ev === 'DELETE') { if (i >= 0) oa.tickets.splice(i, 1); return; }
        const rec = ticketOfRow(r);
        if (i >= 0) oa.tickets[i] = Object.assign(oa.tickets[i], rec); else oa.tickets.push(rec);
    }
    /* ---- 日程（个人日历）：A 创建的会议 B 能立刻看到 ---- */
    function schedOfRow(r) {
        const p = r.payload || {};
        return Object.assign({}, p, {
            id: r.id, emp: up(r.emp_no) || p.emp || '',
            date: r.sched_date || p.date || '', start: p.start || '', end: p.end || '',
            title: r.title || p.title || '', place: p.place || '',
            color: p.color || 'blue', priority: p.priority || 'normal', done: !!p.done
        });
    }
    function schedToRow(s) {
        return {
            id: s.id, ver: verOf(), emp_no: up(s.emp || meNo()),
            sched_date: s.date || '', title: s.title || '',
            payload: { start: s.start || '', end: s.end || '', place: s.place || '', color: s.color || 'blue', priority: s.priority || 'normal', done: !!s.done },
            updated_at: nowIso()
        };
    }
    function mergeSched(ev, r, old) {
        const oa = O();
        if (!Array.isArray(oa.schedules)) oa.schedules = [];
        const id = ev === 'DELETE' ? old.id : r.id;
        const i = idxOf(oa.schedules, id);
        if (ev === 'DELETE') { if (i >= 0) oa.schedules.splice(i, 1); return; }
        const rec = schedOfRow(r);
        if (i >= 0) oa.schedules[i] = Object.assign(oa.schedules[i], rec); else oa.schedules.push(rec);
    }
    function oaMailArr() {
        const oa = O();
        if (!oa.mail) oa.mail = { ai: '', tip: '', list: [] };
        if (!Array.isArray(oa.mail.list)) oa.mail.list = [];
        return oa.mail.list;
    }

    /* ---- 审批 ---- */
    function apprOfRow(r) {
        const p = r.payload || {};
        const a = Object.assign({}, p, {
            id: r.id, no: r.id, by: up(r.by_no), who: r.by_name || p.who || '',
            state: r.state || p.state || '', cls: r.cls || p.cls || '',
            target: r.target || '', note: r.note || '',
            createdAt: r.created_at_text || p.createdAt || ''
        });
        if (Array.isArray(r.logs) && r.logs.length) a.log = r.logs.slice();
        return a;
    }
    function apprToRow(a) {
        const keep = {};
        Object.keys(a || {}).forEach(k => { if (k !== 'log') keep[k] = a[k]; });
        return {
            id: oaApprId(a), ver: verOf(), by_no: up(a.by || meNo()), by_name: a.who || myName(),
            type: a.type || '', state: a.state || '', cls: a.cls || '', target: a.target || '',
            note: a.note || '', created_at_text: oaApprDateOf(a), payload: keep,
            logs: Array.isArray(a.log) ? a.log : [], updated_at: nowIso()
        };
    }
    function mergeApproval(ev, r, old) {
        const oa = O();
        if (!Array.isArray(oa.approvals)) oa.approvals = [];
        const id = ev === 'DELETE' ? old.id : r.id;
        const i = idxOf(oa.approvals, id);
        if (ev === 'DELETE') { if (i >= 0) oa.approvals.splice(i, 1); return; }
        const rec = apprOfRow(r);
        if (i >= 0) oa.approvals[i] = Object.assign(oa.approvals[i], rec); else oa.approvals.unshift(rec);
    }

    /* ---- 待办 ---- */
    function todoOfRow(r) {
        return {
            id: r.id, lv: r.lv || 'normal', lvText: r.lv_text || '普通', title: r.title || '',
            type: r.type || '', note: r.note || '', detail: r.detail || '',
            time: r.time_text || '', by: up(r.by_no), done: !!r.done,
            assignee: up(r.assignee || ''), assigner: up(r.assigner || ''), assignerName: r.assigner_name || '',
            status: r.status || '', report: r.report || '', files: r.files || [],
            reviewNote: r.review_note || '', reportedAt: r.reported_at || '', checklist: r.checklist || ''
        };
    }
    function todoToRow(t) {
        const done = String(t.status || '') === '已完成' || !!t.done;
        return {
            id: t.id || ('TD' + Date.now()), ver: verOf(), by_no: up(t.by || meNo()),
            lv: t.lv || 'normal', lv_text: t.lvText || '普通', title: t.title || '',
            type: t.type || '', note: t.note || '', detail: t.detail || '',
            time_text: t.time || '', done: done,
            assignee: up(t.assignee || ''), assigner: up(t.assigner || ''), assigner_name: t.assignerName || '',
            status: t.status || '', report: t.report || '', files: t.files || [],
            review_note: t.reviewNote || '', reported_at: t.reportedAt || '', checklist: t.checklist || '',
            updated_at: nowIso()
        };
    }
    function mergeTodo(ev, r, old) {
        const oa = O();
        if (!Array.isArray(oa.todos)) oa.todos = [];
        const id = ev === 'DELETE' ? old.id : r.id;
        let i = idxOf(oa.todos, id);
        if (i < 0) i = oa.todos.findIndex(x => x && !x.id && x.title === r.title && String(x.by || '') === String(r.by_no || ''));
        if (ev === 'DELETE') { if (i >= 0) oa.todos.splice(i, 1); return; }
        const rec = todoOfRow(r);
        if (i >= 0) oa.todos[i] = Object.assign(oa.todos[i], rec);
        else oa.todos.unshift(rec);
    }

    /* ---- 动态 ---- */
    function feedOfRow(r) {
        return {
            id: r.id, who: r.who_name || '', by: up(r.by_no || ''), topic: r.topic || '', body: r.body || '',
            files: r.files || [], createdAt: r.created_at_text || '', pinned: !!r.pinned,
            kind: r.kind || 'notice', status: r.status || '', from: r.from_text || '', to: r.to_text || '',
            delegate: r.delegate || '', ack: Array.isArray(r.ack) ? r.ack.map(up) : [], active: r.active !== false
        };
    }
    function feedToRow(f) {
        return {
            id: f.id || ('FD' + Date.now()), ver: verOf(), by_no: meNo(), who_name: f.who || myName(),
            topic: f.topic || '', body: f.body || '', files: f.files || [],
            created_at_text: f.createdAt || '', pinned: !!f.pinned,
            kind: f.kind || 'notice', status: f.status || '', from_text: f.from || '', to_text: f.to || '',
            delegate: f.delegate || '', ack: Array.isArray(f.ack) ? f.ack : [],
            active: f.active !== false, updated_at: nowIso()
        };
    }
    function mergeFeed(ev, r, old) {
        const oa = O();
        if (!Array.isArray(oa.feeds)) oa.feeds = [];
        const id = ev === 'DELETE' ? old.id : r.id;
        const i = idxOf(oa.feeds, id);
        if (ev === 'DELETE') { if (i >= 0) oa.feeds.splice(i, 1); return; }
        const rec = feedOfRow(r);
        if (i >= 0) oa.feeds[i] = Object.assign(oa.feeds[i], rec); else oa.feeds.push(rec);
    }

    /* ---- 群聊（只有自建群会上云；种子群是写死在页面里的） ---- */
    function groupToRow(g) {
        const nos = (Array.isArray(g.memberNos) && g.memberNos.length ? g.memberNos
            : (g.members || []).map(n => {
                const p = (typeof oaStaffByName === 'function' ? oaStaffByName(n) : null);
                return p ? p.emp_no : '';
            })).map(up).filter(Boolean);
        if (meNo() && nos.indexOf(meNo()) < 0) nos.push(meNo());
        return {
            id: g.id || ('G' + Date.now()), ver: verOf(),
            name: g.n || '', owner_no: meNo(),
            members: g.members || nos, member_nos: nos,
            headcount: Number(g.m) || 0, pinned: !!g.pinned, updated_at: nowIso()
        };
    }
    function mergeGroup(ev, r, old) {
        const oa = O();
        if (!Array.isArray(oa.chats)) oa.chats = [];
        const row = ev === 'DELETE' ? old : r;
        const c = oa.chats.filter(x => x && x.id === row.id)[0];
        if (ev === 'DELETE') {
            const i = oa.chats.indexOf(c);
            if (i >= 0) oa.chats.splice(i, 1);
            return;
        }
        if (c) { c.members = row.members || []; c.memberNos = row.members || []; return; }
        if (row.owner_no === meNo()) return; /* 自己刚建的，本地已经有了 */
        oa.chats.unshift({
            id: row.id, n: row.name || '', m: row.headcount || (row.members || []).length, on: 0,
            last: '群聊已创建', time: '刚刚', unread: 0, pinned: !!row.pinned,
            chat: [], members: row.members || [], memberNos: row.members || []
        });
    }

    /* ---- 聊天：群聊按 thread_key === 群名；私聊按 thread_key === "A|B" ---- */
    function mergeChat(ev, r, old) {
        const oa = O();
        const row = ev === 'DELETE' ? old : r;
        const key = row.thread_key || '';
        const kind = row.kind || 'group';
        const id = row.id;
        const fromMe = up(row.from_no) === meNo();
        /* 别的账号发的消息，先在那条会话上挂个「未读」标记；
           B 设备的收件箱靠这个数字长出来（会话还没在本地建出来时也要算）。 */
        if (ev === 'INSERT' && !fromMe) {
            if (kind !== 'group') {
                if (!Array.isArray(row.member_nos)) row.member_nos = String(key).split('|').map(up);
                if (row.member_nos.indexOf(meNo()) < 0) return;
            }
            if (!oa._chatPing) oa._chatPing = {};
            oa._chatPing[key] = (Number(oa._chatPing[key]) || 0) + 1;
        }
        if (kind === 'group') {
            const c = (oa.chats || []).filter(x => x && x.n === key)[0];
            if (!c) return;
            if (!Array.isArray(c.chat)) c.chat = [];
            const i = c.chat.findIndex(x => x && x._id === id);
            if (ev === 'DELETE') { if (i >= 0) c.chat.splice(i, 1); return; }
            const item = { me: fromMe, t: row.body || '', time: row.time_text || '今天', files: row.files || [], _id: id };
            if (!fromMe) item.who = row.from_name || '';
            if (i >= 0) c.chat[i] = Object.assign(c.chat[i], item); else c.chat.push(item);
            if (ev === 'INSERT' && !fromMe) {
                c.last = (row.from_name || '') + '：' + (row.body || '[附件]');
                c.time = String(row.time_text || '').replace('今天 ', '');
                if (!chatOpen(key, 'group')) c.unread = (Number(c.unread) || 0) + 1;
            }
        } else {
            const parts = key.split('|');
            if (!Array.isArray(oa.threads)) oa.threads = [];
            let th = oa.threads.filter(t => t && ((t.a + '|' + t.b === key) || (t.b + '|' + t.a === key)))[0];
            if (!th) { th = { a: parts[0] || '', b: parts[1] || '', msgs: [] }; oa.threads.push(th); }
            if (!Array.isArray(th.msgs)) th.msgs = [];
            const i = th.msgs.findIndex(x => x && x._id === id);
            if (ev === 'DELETE') { if (i >= 0) th.msgs.splice(i, 1); return; }
            const item = { from: row.from_name || '', t: row.body || '', time: row.time_text || '今天', files: row.files || [], _id: id };
            /* 别人发的先挂 unread：通讯录上的气泡、导航红点都靠这个标记，
               本地没建过会话也能亮起来（旧版这里只 push，没有未读语义）。 */
            if (ev === 'INSERT' && !fromMe) item.unread = !chatOpen(key, kind);
            if (i >= 0) th.msgs[i] = Object.assign(th.msgs[i], item); else th.msgs.push(item);
            th.seen = false;
        }
        if (ev === 'INSERT' && !fromMe && chatOpen(key, kind)) liveChatAppend(key, kind);
        /* 不管聊天窗开没开，导航红点/通讯录气泡都要跟着动 */
        try { if (typeof refreshOaBadges === 'function') refreshOaBadges(); } catch (e) {}
        try { if (typeof oaUnreadBarSync === 'function') oaUnreadBarSync(); } catch (e) {}
    }
    function chatOpen(key, kind) {
        const el = document.getElementById('oaChat');
        if (!el || !el.classList.contains('open')) return false;
        const t = el._target;
        if (!t) return false;
        if (kind === 'group') return !!(t.type === 'group' && t.ref && t.ref.n === key);
        return !!(t.type === 'thread' && t.ref && (t.ref.a + '|' + t.ref.b === key || t.ref.b + '|' + t.ref.a === key));
    }
    function liveChatAppend(key, kind) {
        try {
            const el = document.getElementById('oaChat');
            const t = el && el._target;
            if (!t) return;
            const mine = myName();
            if (kind === 'group') {
                const c = t.ref;
                if (typeof renderChatBody === 'function') renderChatBody(c.chat || [], c.n, true);
                c.unread = 0;
            } else {
                const th = t.ref;
                const vw = (th.msgs || []).map(m => ({ me: m.from === mine, who: m.from, t: m.t, time: m.time, files: m.files || [] }));
                if (typeof chatMarkSeen === 'function') chatMarkSeen();
                if (typeof renderChatBody === 'function') renderChatBody(vw, t.peer, true);
            }
        } catch (e) {}
    }

    /* ============================================================
     * 4. 写队列：先本地（页面已经改过），再推云端；失败排队重试
     * ============================================================ */
    const QUEUE = [];
    function enqueue(job) {
        QUEUE.push(job);
        flushQueue();
    }
    async function flushQueue() {
        if (flushing || !QUEUE.length) return;
        if (st.mode !== 'live') return;
        flushing = true;
        const job = QUEUE.shift();
        try { await runJob(job); } catch (e) {}
        flushing = false;
        if (QUEUE.length) { clearTimeout(timer); timer = setTimeout(flushQueue, 2500); }
    }
    async function runJob(job) {
        try {
            if (job.kind === 'read') {
                await sbRest('oa_mail_reads?on_conflict=mail_id,emp_no', {
                    method: 'POST',
                    headers: { Prefer: 'resolution=merge-duplicates,return=minimal' },
                    body: JSON.stringify(job.rows)
                });
                st.lastSyncAt = Date.now();
                pingAll();
                return;
            }
            const r = await sbRest(TABLE_OF[job.kind] + '?on_conflict=id', {
                method: 'POST',
                headers: { Prefer: 'resolution=merge-duplicates,return=minimal' },
                body: JSON.stringify(job.rows)
            });
            if (!r.ok) throw new Error('HTTP ' + r.status);
            st.lastSyncAt = Date.now();
            pingAll();
            st.msg = '实时通道：已同步 ' + job.rows.length + ' 条';
            sysMsg();
        } catch (e) {
            job.tries = (job.tries || 0) + 1;
            if (job.tries < 6) QUEUE.push(job);
            st.msg = '写入排队（' + ((e && e.message) || e) + '），联网后自动补传';
            sysMsg();
        }
    }

    /* ============================================================
     * 5. 对页面公开的接口
     * ============================================================ */
    const OALive = {
        get mode() { return st.mode; },
        get status() { return st.status; },
        get msg() { return st.msg; },
        get pending() { return QUEUE.length; },
        get lastSyncAt() { return st.lastSyncAt; },
        boot: boot,

        /* 统一入口：kind = mail | approval | todo | feed | ticket | group | chat */
        sync(kind, obj) {
            if (st.mode !== 'live' || !obj) return false;
            let row = null;
            if (kind === 'mail') row = mailToRow(obj);
            else if (kind === 'approval') row = apprToRow(obj);
            else if (kind === 'todo') row = todoToRow(obj);
            else if (kind === 'feed') row = feedToRow(obj);
            else if (kind === 'group') row = groupToRow(obj);
            else if (kind === 'ticket') row = ticketToRow(obj);
            else if (kind === 'sched') row = schedToRow(obj);
            if (!row) return false;
            enqueue({ kind, rows: [row] });
            return true;
        },

        /* 审批链是「服务端也有状态」的东西：payload 里同时写 chain / chainSig / stage，
           这样 B 台收到推送后接着批，链路不会退回第一关重算。单独暴露出来，
           是为了让流转时能只推这一张单子（不刷新其它页）。 */
        syncApproval(a) {
            if (st.mode !== 'live' || !a) return false;
            return OALive.sync('approval', a);
        },

        /* 删除一条（本地已经 splice 掉） */
        remove(kind, id) {
            if (st.mode !== 'live' || !id) return false;
            sbRest(TABLE_OF[kind] + '?id=eq.' + encodeURIComponent(id) + '&ver=eq.' + verOf(), { method: 'DELETE' })
                .then(() => pingAll()).catch(() => {});
            return true;
        },

        /* 邮件已读：本地 read[] 已加，这里同步到 oa_mail_reads */
        readMail(id) {
            if (st.mode !== 'live' || !id) return false;
            enqueue({ kind: 'read', rows: [{ mail_id: id, emp_no: meNo(), read_at: nowIso() }] });
            return true;
        },

        /* 聊天发送：target 为 chatEl._target（{type:'thread'|'group', ...}）
         * rec 是页面刚推进数组的那条消息对象，这里把云端 id 回填成 _id，
         * 这样服务端把它推回来时能对上号，不会出现同一条消息两遍。 */
        sendChat(target, text, files, rec) {
            if (st.mode !== 'live' || !target) return false;
            const my = myName();
            const id = 'MSG' + Date.now() + Math.floor(Math.random() * 900);
            const row = {
                id: id,
                ver: verOf(),
                kind: target.type === 'group' ? 'group' : 'dm',
                thread_key: target.type === 'group' ? target.ref.n : [my, target.peer].join('|'),
                member_nos: (() => {
                    if (target.type === 'group') {
                        if (Array.isArray(target.ref.memberNos) && target.ref.memberNos.length) return target.ref.memberNos.map(up);
                        return (target.ref.members || []).map(n => {
                            const p = (typeof oaStaffByName === 'function' ? oaStaffByName(n) : null);
                            return p ? up(p.emp_no) : '';
                        }).filter(Boolean);
                    }
                    const peer = (typeof oaStaffByName === 'function' ? oaStaffByName(target.peer) : null);
                    const a = meNo(), b = peer ? up(peer.emp_no) : '';
                    return b && b !== a ? [a, b] : [a];
                })(),
                from_no: meNo(), from_name: my, body: text || '',
                time_text: tonight(), files: files || [], created_at: nowIso()
            };
            if (rec && typeof rec === 'object') rec._id = id;
            enqueue({ kind: 'chat', rows: [row] });
            return id;
        },

        /* 首次把整份本地数据推上线（管理员「上传到云端」） */
        pushAll() {
            if (st.mode !== 'live') { toast('云端新表未建立，请先执行 SQL'); return false; }
            const oa = O();
            const jobs = [];
            (oa.mail && oa.mail.list || []).forEach(m => jobs.push({ kind: 'mail', rows: [mailToRow(m)] }));
            (oa.approvals || []).forEach(a => jobs.push({ kind: 'approval', rows: [apprToRow(a)] }));
            (oa.todos || []).forEach(t => jobs.push({ kind: 'todo', rows: [todoToRow(t)] }));
            (oa.feeds || []).forEach(f => jobs.push({ kind: 'feed', rows: [feedToRow(f)] }));
            (oa.mail && oa.mail.list || []).forEach(m => (m.read || []).forEach(no => jobs.push({ kind: 'read', rows: [{ mail_id: m.id, emp_no: up(no), read_at: nowIso() }] })));
            jobs.forEach(j => QUEUE.push(j));
            flushQueue();
            toast('已提交 ' + jobs.length + ' 条记录，稍等片刻再看「实时通道」状态');
            return true;
        },

        resubscribe() { if (st.mode === 'live') subscribe(); },

        /* 是否真正接通（页面用它决定「实时通道」状态文案） */
        ready() { return st.mode === 'live' && !!SID; },

        /* 手动整体拉一次：把本版本的所有行并进当前页面（管理面板「从实时通道拉一遍」）
         * ——断网/换设备后不用等被动的 postgres_changes 推送。 */
        async pullAll() {
            if (!this.ready()) throw new Error('实时通道未接通');
            const v = verOf();
            const tables = [
                ['oa_mails', 'mail'], ['oa_approvals', 'approval'],
                ['oa_todos', 'todo'], ['oa_feeds', 'feed'], ['oa_groups', 'group'], ['oa_tickets', 'ticket'],
                ['oa_schedules', 'sched']
            ];
            let n = 0;
            /* 增量游标：记下上次拉到的最晚 updated_at。Realtime 推送偶尔丢包时，
               兜底轮询只需要拉「比本地新」的那几行，而不是每 20 秒把 2000 行全量重拉一遍。
               首次拉取（cursor 为空）走全量。 */
            const cur0 = cursorGet() || '';
            let cursor = cur0;
            const since = cur0 ? 'updated_at=gt.' + encodeURIComponent(cur0) + '&' : '';
            for (const t of tables) {
                const r = await sbRest(t[0] + '?ver=eq.' + encodeURIComponent(v) + '&' + since + 'order=updated_at.asc&limit=2000');
                if (!r.ok) { if (r.status === 404) throw new Error('NO_TABLES'); continue; }
                const rows = Array.isArray(r.body) ? r.body : [];
                /* 补拉回来的行比本地还新 → 直接把游标往前推 */
                rows.forEach(row => {
                    if (row.updated_at && (!cursor || String(row.updated_at) > cursor)) cursor = String(row.updated_at);
                    if (t[1] === 'mail') mergeMail('UPSERT', row, {});
                    else if (t[1] === 'approval') mergeApproval('UPSERT', row, {});
                    else if (t[1] === 'todo') mergeTodo('UPSERT', row, {});
                    else if (t[1] === 'feed') mergeFeed('UPSERT', row, {});
                    else if (t[1] === 'ticket') mergeTicket('UPSERT', row, {});
                    else if (t[1] === 'sched') mergeSched('UPSERT', row, {});
                    else mergeGroup('UPSERT', row, {});
                    n++;
                });
            }
            /* 聊天消息单独拉一遍：群聊按 thread_key 对群名，私聊按 "工号A|工号B"。
               mergeChat 本身按 id 幂等，重复拉到同一条只会覆盖不会重复插入。
               注意：这里按 created_at 排序（消息是追加的、不可改），但增量游标仍用
               updated_at —— 需要 oa_messages 表上有这一列（supabase-oa-live.sql 已补）。 */
            try {
                const rc = await sbRest('oa_messages?ver=eq.' + encodeURIComponent(v) + '&' + since + 'order=created_at.asc&limit=2000');
                if (rc.ok && Array.isArray(rc.body)) {
                    rc.body.forEach(row => {
                        if (row.updated_at && (!cursor || String(row.updated_at) > cursor)) cursor = String(row.updated_at);
                        mergeChat('INSERT', row, {}); n++;
                    });
                }
            } catch (e) {}
            /* 已读回执单独拉一遍，合并进每封邮件的 read[] */
            try {
                const rr = await sbRest('oa_mail_reads?select=mail_id,emp_no&limit=5000');
                if (rr.ok && Array.isArray(rr.body)) {
                    const byMail = {};
                    rr.body.forEach(x => { (byMail[x.mail_id] = byMail[x.mail_id] || []).push(up(x.emp_no)); });
                    oaMailArr().forEach(m => {
                        const add = byMail[m.id];
                        if (!add) return;
                        m.read = Array.from(new Set((Array.isArray(m.read) ? m.read : []).map(up).concat(add)));
                    });
                }
            } catch (e) {}
            save();
            /* 游标只在"这一轮确实有行回来"时前推；空轮次保持原值，
               否则服务器时钟与本地微差会让下一轮漏行。 */
            if (cursor && cursor !== cur0) cursorSet(cursor);
            try { oaMailSyncUnread(); refreshOaBadges(); } catch (e) {}
            repaint(O().view || '');
            st.lastSyncAt = Date.now();
            st.msg = '实时通道：已拉取 ' + n + ' 条';
            sysMsg();
            return n;
        },

        /* 定时兜底：Realtime 推送偶尔会丢（网络抖动、页面进后台），
         * 每 25 秒静默拉一次增量，保证 A 设备发的消息 B 设备一定能看到。 */
        startPolling(ms) {
            if (pollTimer) return;
            const gap = Math.max(8000, Number(ms) || 20000);
            pollTimer = setInterval(() => {
                if (!this.ready() || document.hidden) return;
                this.pullAll().catch(() => {});
            }, gap);
        },
        stopPolling() { if (pollTimer) { clearInterval(pollTimer); pollTimer = null; } },

        /* 退出登录：断开订阅、淡掉会话令牌；本地数据保留 */
        shutdown() {
            try { if (client && channel) client.removeChannel(channel); } catch (e) {}
            try { if (client && pingCh) client.removeChannel(pingCh); } catch (e) {}
            channel = null; pingCh = null;
            this.stopPolling();
            setSid('');
            st.mode = 'legacy';
            st.status = 'idle';
            st.msg = '未连接';
            QUEUE.length = 0;
            sysMsg();
        }
    };
    window.OALive = OALive;

    window.addEventListener('online', () => { if (st.mode === 'live') flushQueue(); });
})();
