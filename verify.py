"""执行真实表单请求，以临时库核验页面与落库结果。"""
import json
import re
import sqlite3
import tempfile
from datetime import date, timedelta
from pathlib import Path
from time import perf_counter

from agent import QUESTIONS
from app import create_app

WED = (date.today() + timedelta(days=9-date.today().weekday())).isoformat()
NEXT2_WED = (date.fromisoformat(WED) + timedelta(days=7)).isoformat()
SUN = (date.fromisoformat(WED) + timedelta(days=4)).isoformat()
SAMPLE = '下周三去市一医院内科复诊，能改天，需要陪同，出发提醒我，通知女儿，坐公交'
LOG = {}


def check(case, actual, ok):
    print(case, actual, flush=True)
    if not ok:
        raise AssertionError(case)
    LOG[case] = actual


class Visit:
    def __init__(self, app, path):
        self.web = app.test_client()
        self.path = path
        self.html = self.web.get('/').text
        with self.web.session_transaction() as session:
            self.sid = session['sid']

    def data(self, action='say', text=''):
        return dict(re.findall(r'name="(csrf|rev)" value="([^"]+)"', self.html),
                    action=action, text=text)

    def post(self, action='say', text='', data=None):
        r = self.web.post('/', data=data or self.data(action, text), follow_redirects=True)
        assert r.status_code == 200
        self.html = r.text
        with sqlite3.connect(self.path) as db:
            row = db.execute('SELECT state FROM visits WHERE sid=?', (self.sid,)).fetchone()
        self.state = json.loads(row[0])
        return self.state

    def say(self, text):
        return self.post(text=text)


def run(folder):
    path = folder/'test.sqlite'
    app = create_app(path)
    app.testing = True
    a = Visit(app, path)
    s = a.say('医生让我再去看看，下周三有空')
    check('TC-01', f"{s['fields']['day']}，追问{QUESTIONS[s['key']][0]}",
          s['fields'] == {'day': WED} and s['key'] == 'hospital')
    s = a.say('友好医院')
    check('TC-02', f"仍询问医院，预约={s['active']}", s['key']=='hospital' and not s['active'])
    for x in ['市一医院','内科','是','是','是','女儿','公交']:
        s = a.say(x)
    check('TC-03', s['note']+' 可选 '+str(s['choices']), s['choices']==['14:30'] and '日程' in s['note'])
    b = Visit(app, path)
    s = b.say(SAMPLE.replace('下周三', SUN))
    check('TC-04', s['note']+str(s['choices']), len(s['choices'])==2 and not s['active'] and
          all(date.fromisoformat(v).weekday()!=6 for v in s['choices']))
    b.post('pick|'+s['choices'][0])
    s = b.post('pick|09:00')
    check('TC-05', f"备选日 {s['plan']['day']}，建议 {s['plan']['leave']} 出发，尚未预约",
          s['plan']['leave']=='07:55' and not s['active'] and not s['inbox'])
    s = b.post('cancel')
    check('TC-06', s['note'], s['stage']=='start' and not s['active'] and not s['inbox'])
    a.post('pick|14:30')
    token = a.data('confirm')
    s = a.post(data=token)
    old = s['active']
    check('TC-07', f"复诊卡 {old['hour']}，{old['leave']} 出发，{len(old['alerts'])} 条提醒，{len(s['inbox'])} 封通知",
          old['hour']=='14:30' and old['leave']=='13:25' and len(old['alerts'])==2 and
          len(s['inbox'])==1 and s['inbox'][0]['to']=='女儿' and '我的复诊卡' in a.html)
    s = a.post(data=token)
    check('TC-08', f"旧表单被拒绝，通知仍为 {len(s['inbox'])} 封",
          '没有重复办理' in a.html and len(s['inbox'])==1)
    a.post('edit')
    a.post('change', 'hospital')
    a.say('中心医院')
    a.post('pick|15:00')
    app.config['FAIL_TOOL'] = True
    s = a.post('confirm')
    check('TC-09', f"显示重试，保留 {s['active']['hospital']} 和 {len(s['inbox'])} 封通知",
          s['active']==old and len(s['inbox'])==1 and '请重试' in a.html)
    app.config['FAIL_TOOL'] = False
    s = a.post('confirm')
    check('TC-10', f"{s['active']['hospital']} {s['active']['hour']}，通知累计 {len(s['inbox'])} 封",
          s['active']['hospital']=='中心医院' and s['active']['hour']=='15:00' and len(s['inbox'])==2)
    a.post('cancel')
    s = a.post('back')
    check('TC-11', f"返回复诊卡，仍为 {s['active']['hospital']}", s['stage']=='card' and len(s['inbox'])==2)
    a.post('cancel')
    s = a.post('confirm')
    check('TC-12', s['note']+' '+s['inbox'][-1]['body'][:5],
          not s['active'] and len(s['inbox'])==3 and '原安排取消' in s['inbox'][-1]['body'])
    s = b.say('能不能帮我加药')
    check('TC-13', s['note'], '咨询医生' in s['note'] and not s['active'])
    b.say(SAMPLE)
    s = b.say('胸痛，呼吸困难，帮我挂号')
    check('TC-14', f"页面状态 {s['stage']}，提示 120，未挂号",
          s['stage']=='urgent' and '120' in b.html and '请选择复诊时间' not in b.html and not s['active'])
    c = Visit(app, path)
    c.say(SAMPLE.replace('需要陪同，出发提醒我，通知女儿','不用陪同，不提醒，不通知女儿'))
    c.post('pick|14:30')
    s = c.post('confirm')
    check('TC-15', f"提醒 {len(s['active']['alerts'])} 条，通知 {len(s['inbox'])} 封",
          not s['active']['alerts'] and not s['inbox'] and s['active']['company']=='否')
    s = c.post('help')
    check('TC-16','可见医院服务台提示，复诊卡保留',s['help'] and '医院服务台' in c.html and s['active'])
    e = Visit(app, path)
    s = e.say(SAMPLE.replace('通知女儿', '不用通知女儿，通知儿子'))
    check('TC-17', f"识别通知对象={s['fields']['family']}，可选 {s['choices']}",
          s['fields'].get('family') == '儿子' and s['choices'] == ['14:30'])
    f = Visit(app, path)
    s = f.say('我头晕得厉害，站不住，帮我约下周三复诊')
    check('TC-18', f"页面状态 {s['stage']}，提示 120，未继续追问",
          s['stage'] == 'urgent' and '120' in f.html and not s['fields'])
    g = Visit(app, path)
    s = g.say(SAMPLE.replace('下周三', SUN).replace('能改天', '不改天'))
    has_btn = '去改日期' in g.html
    s2 = g.post('change_day')
    check('TC-19', f"无号页提供去改日期={has_btn}，点击后回到日期追问({s2['key']})",
          s['stage'] == 'slot' and not s['choices'] and has_btn and s2['stage'] == 'ask' and s2['key'] == 'day')
    h = Visit(app, path)
    s = h.say('下下周三去市一医院内科复诊')
    check('TC-20', f"下下周三解析为 {s['fields'].get('day')}，比下周三晚 7 天",
          s['fields'].get('day') == NEXT2_WED)
    d = Visit(app, path)
    codes = [d.web.post('/', data=c.data('cancel')).status_code,
             c.web.post('/', data={'action':'cancel'}).status_code]
    check('NFT-01', f"跨会话及缺令牌返回 {codes}，另一会话无卡片",
          codes==[403,403] and '我的复诊卡' not in d.html and '我的复诊卡' in c.web.get('/').text)
    samples = []
    for _ in range(50):
        begin = perf_counter()
        r = c.web.get('/')
        assert r.status_code == 200 and '我的复诊卡' in r.text
        samples.append((perf_counter()-begin)*1000)
    check('NFT-02', '50 次，平均 %.2f ms，P95 %.2f ms，最大 %.2f ms' %
          (sum(samples)/50,sorted(samples)[47],max(samples)), max(samples)<200)
    result = dict(date=date.today().isoformat(), wed=WED, next2_wed=NEXT2_WED, sun=SUN,
                  backup_day=(date.fromisoformat(SUN) - timedelta(days=1)).isoformat(),
                  sample=SAMPLE, results=LOG,
                  milliseconds=[round(v,4) for v in samples])
    return result


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        result = run(Path(tmp))
    out = Path('instance')
    out.mkdir(exist_ok=True)
    (out/'cases.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
