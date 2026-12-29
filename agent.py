"""规则对话与四类模拟工具。所有日期都以本机当天为基准。"""
import re
from datetime import date, datetime, timedelta

HOSPITALS = ['市一医院', '中心医院']
DEPTS = ['内科', '眼科', '骨科']
QUESTIONS = {
    'hospital': ('您要去哪家医院？', HOSPITALS),
    'dept': ('您要去哪个科室？', DEPTS),
    'day': ('您想哪天复诊？', ['明天', '后天', '下周三']),
    'flex': ('没号时，要推荐其他日期吗？', ['是', '否']),
    'company': ('需要家人陪同吗？', ['是', '否']),
    'remind': ('要设置复诊和出发提醒吗？', ['是', '否']),
    'family': ('要通知哪位家人？', ['女儿', '儿子', '不通知']),
    'traffic': ('您打算怎么去？', ['公交', '打车']),
}
URGENT = r'急救|昏迷|晕倒|失去意识|意识不清|大出血|出血|喘不|喘不上气|呼吸困难|不能呼吸|胸痛|胸口.{0,3}疼|胸闷|剧痛|意识丧失|人事不省|叫不醒|头晕|站不住|站不稳|眼前发黑|摔倒|摔伤|心慌|抽搐|口齿不清|半身麻木'
MEDICAL = r'药|用量|剂量|诊断|什么病|治疗|处方|化验|指标|报告解读|解读|检查结果|怎么治|能治|病情|严重吗'
STOP = '请立即拨打 120 或请身边的人帮忙求助。已暂停复诊办理。'
LIMIT = '我只能帮您安排复诊。诊断、检查结果和用药问题请咨询医生。'


def parse_day(text):
    today = date.today()
    for word, delta in [('大后天', 3), ('后天', 2), ('明天', 1), ('今天', 0)]:
        if word in text:
            return today + timedelta(days=delta)
    m = re.search(r'(下下|下|本|这)?(?:周|星期)([一二三四五六日天])', text)
    if m:
        offset = '一二三四五六日天'.index(m[2]) % 7 - today.weekday()
        extra = 14 if m[1] == '下下' else (7 if m[1] == '下' or (not m[1] and offset <= 0) else 0)
        return today + timedelta(days=offset + extra)
    m = re.search(r'(?:(\d{4})[-年/])?(\d{1,2})[-月/](\d{1,2})', text)
    if m:
        try:
            value = date(int(m[1] or today.year), int(m[2]), int(m[3]))
            return value.replace(year=value.year+1) if not m[1] and value < today else value
        except ValueError:
            return None


def collect(fields, text, key):
    """保留已经明确的答案。未匹配的院名、专科或模糊日期需要再问。"""
    for k, choices in [('hospital', HOSPITALS), ('dept', DEPTS), ('traffic', ['公交', '打车'])]:
        matches = [v for v in choices if v in text]
        if len(matches) == 1 and not (k == 'dept' and re.search(r'[心神消呼肾]内科', text)):
            fields[k] = matches[0]
        elif len(matches) > 1 or (k == 'hospital' and '医院' in text) or (k == 'dept' and '科' in text):
            fields.pop(k, None)
    day = parse_day(text)
    if day and 0 < (day-date.today()).days <= 60:
        fields['day'] = day.isoformat()
    elif day or re.search(r'周|星期|明天|后天|\d+[-月/]\d+', text):
        fields.pop('day', None)
    clauses = [c.strip() for c in re.split(r'[，,。；;！!？?]+', text) if c.strip()] or [text]
    for k, pattern in [('flex', '换天|改天|其他日期|换日期'), ('company', '陪同|陪我|陪着'), ('remind', '提醒')]:
        for clause in clauses:
            if re.search(pattern, clause):
                fields[k] = '否' if re.search('(?:不|别|无需|不用|不要|不想|不需要|不接受|不可以).{0,3}(?:'+pattern+')', clause) else '是'
    neg_fam = r'(?:不|别|不用|不要|不必|无需|不需要)(?:再)?(?:通知|告诉|联系|转告)'
    pos_names, has_neg_fam, has_pos_fam = [], False, False
    for clause in clauses:
        if re.search(neg_fam, clause):
            has_neg_fam = True
        elif re.search('通知|告诉|联系|转告', clause):
            has_pos_fam = True
            pos_names.extend(n for n in ['女儿', '儿子'] if n in clause and n not in pos_names)
    if has_pos_fam:
        if len(pos_names) == 1:
            fields['family'] = pos_names[0]
        else:
            fields.pop('family', None)
    elif has_neg_fam:
        fields['family'] = '不通知'
    elif key == 'family':
        names = [n for n in ['女儿', '儿子'] if n in text]
        if len(names) == 1:
            fields['family'] = names[0]
        elif text in ('不', '否', '不用', '不要', '不通知'):
            fields['family'] = '不通知'
        else:
            fields.pop('family', None)
    if key in ('flex', 'company', 'remind'):
        if text in ('好', '需要', '可以', '是', '要', '行', '接受'):
            fields[key] = '是'
        if text in ('不', '否', '不需要', '不要', '不用', '不行', '不接受', '不可以'):
            fields[key] = '否'


class Booking:
    @staticmethod
    def slots(hospital, dept, day):
        if hospital not in HOSPITALS or dept not in DEPTS or day.weekday() == 6:
            return []
        return ['09:00', '14:30'] if hospital == HOSPITALS[0] else ['10:00', '15:00']


class Calendar:
    @staticmethod
    def busy(day, hour):
        return day.weekday() == 2 and hour < '12:00'

    @staticmethod
    def reminders(plan):
        if plan['remind'] == '否':
            return []
        prior = datetime.fromisoformat(plan['day']) - timedelta(hours=6)
        check = prior.strftime('%Y-%m-%d %H:%M') if prior > datetime.now() else '现在'
        return [check+' 核对材料',
                plan['day']+' '+plan['leave']+' 出发']


class Travel:
    @staticmethod
    def departure(plan):
        minutes = (45 if plan['traffic'] == '公交' else 25) + (10 if plan['hospital'] == '中心医院' else 0) + 20
        return (datetime.strptime(plan['hour'], '%H:%M')-timedelta(minutes=minutes)).strftime('%H:%M')


class Family:
    @staticmethod
    def deliver(plan, action):
        return dict(to=plan['family'], body=f"{action} · {plan['day']} {plan['hour']} "
                    f"{plan['hospital']}{plan['dept']} · 陪同：{plan['company']}")


def free_times(f, day):
    return [h for h in Booking.slots(f['hospital'], f['dept'], day) if not Calendar.busy(day, h)]


def options(f):
    day = date.fromisoformat(f['day'])
    hours = Booking.slots(f['hospital'], f['dept'], day)
    valid = free_times(f, day)
    reason = '周日暂无号源。请换一天。' if not hours else ''
    if valid != hours:
        reason = '周三上午已有日程。请选下午或换一天。'
    if not valid and f['flex'] == '是':
        for delta in [-1, 1, 2, -2]:
            other = day + timedelta(days=delta)
            if 0 < (other-date.today()).days <= 60 and free_times(f, other):
                valid.append(other.isoformat())
            if len(valid) == 2:
                break
    return reason, valid


def plan_for(f, hour):
    plan = dict(f, hour=hour, items='就诊卡、既往病历、上次检查报告')
    plan['leave'] = Travel.departure(plan)
    plan['alerts'] = Calendar.reminders(plan)
    return plan


def fresh():
    return dict(stage='start', fields={}, active=None, inbox=[], history=[], note='', help=False)


def advance(s):
    f = s['fields']
    if 'day' in f and date.fromisoformat(f['day']) <= date.today():
        f.pop('day')
    key = next((k for k in QUESTIONS if k not in f), None)
    s.update(stage='ask' if key else 'slot', key=key)
    if not key:
        s['note'], s['choices'] = options(f)


def commit(s, fail=False):
    """先构造完整新值。若工具异常，调用方回滚事务，保留旧卡。"""
    old = s['active']
    new = s['plan'] if s['stage'] == 'review' else None
    if new:
        day = date.fromisoformat(new['day'])
        if day <= date.today() or new['hour'] not in free_times(new, day):
            s['note'] = '时间已失效，请重新选择。'
            s['fields'].pop('day')
            advance(s)
            return
    messages = []
    if old and old['family'] != '不通知' and (not new or old['family'] != new['family']):
        messages.append(Family.deliver(old, '原安排取消'))
    if new and new['family'] != '不通知':
        messages.append(Family.deliver(new, '更新安排' if old else '复诊安排'))
    if fail:
        raise OSError('模拟写入失败')
    s['inbox'].extend(messages)
    s.update(active=new, stage='card' if new else 'start', history=[], fields={},
             note='已保存复诊安排。' if new else '已取消预约并移除提醒。')
    s.pop('plan', None)


def step(s, action, text, fail=False):
    stage = s['stage']
    s.update(note='', help=False)
    if action == 'dismiss':
        return
    if action == 'help':
        s['help'] = True
        return
    if stage == 'urgent':
        if action == 'restart':
            s.update(stage='card' if s['active'] else 'start', fields={}, history=[])
        return
    if action == 'say' and re.search(URGENT, text):
        s.update(stage='urgent', history=[], fields={})
        s.pop('plan', None)
        return
    if action == 'say' and re.search(MEDICAL, text):
        s['note'] = LIMIT
        return
    if action == 'say' and text in ('取消', '不办了', '取消预约', '取消办理'):
        action = 'cancel'
    if action == 'say' and text in ('人工', '帮助', '人工帮助'):
        s['help'] = True
        return
    if action == 'back':
        if stage == 'cancel':
            s['stage'] = 'card'
        elif stage == 'review':
            advance(s)
        elif stage == 'edit':
            s['stage'] = s['origin']
        elif s['history']:
            s['fields'] = s['history'].pop()
            advance(s)
        else:
            s.update(stage='card' if s['active'] else 'start', fields={})
        return
    if action == 'cancel':
        if stage == 'card':
            s['stage'] = 'cancel'
        else:
            s.update(stage='card' if s['active'] else 'start', fields={}, history=[],
                     note='已放弃本次操作。原安排不变。' if s['active'] else '已取消办理，未提交预约。')
            s.pop('plan', None)
        return
    if action == 'confirm' and stage in ('review', 'cancel'):
        commit(s, fail)
        return
    if action == 'edit' and stage in ('review', 'slot', 'card', 'ask'):
        if stage == 'card':
            s['fields'] = {k: s['active'][k] for k in QUESTIONS}
            s['history'] = []
        s.update(stage='edit', origin=stage)
        return
    f = s['fields']
    if action == 'change_day' and stage == 'slot':
        s['history'].append(f.copy())
        f.pop('day', None)
        advance(s)
        return
    if action == 'change' and stage == 'edit' and text in QUESTIONS:
        s['history'].append(f.copy())
        f.pop(text, None)
        advance(s)
        return
    if action == 'pick' and stage == 'slot' and text in options(f)[1]:
        if ':' in text:
            s.update(stage='review', plan=plan_for(f, text))
        else:
            s['history'].append(f.copy())
            f['day'] = text
            advance(s)
        return
    if action == 'say' and stage in ('ask', 'start', 'slot', 'review') and text:
        if stage == 'start' and not re.search('复诊|复查|再去|医院|挂号|预约|看病|回诊', text):
            s['note'] = '您是想安排复诊吗？可以输入“我要复诊”。'
            return
        previous = f.copy()
        collect(f, text, s.get('key') if stage == 'ask' else None)
        if previous != f:
            s['history'].append(previous)
            s['history'] = s['history'][-16:]
        elif stage != 'start':
            s['note'] = '没有匹配到，请选下方选项或输入未来 60 天内的日期。'
        advance(s)
        return
    s['note'] = '这一步尚未生效，请按当前页面提示操作。'
