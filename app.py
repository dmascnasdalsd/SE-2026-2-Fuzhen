"""仅在本机运行的教学应用，每个浏览器会话拥有独立的模拟数据。"""
import json
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, session

from agent import QUESTIONS, STOP, fresh, step


def create_app(db=None):
    app = Flask(__name__)
    path = Path(db or Path(app.instance_path) / 'demo.sqlite')
    path.parent.mkdir(exist_ok=True, parents=True)
    app.config.update(SECRET_KEY=os.environ.get('VISIT_SECRET') or secrets.token_hex(32),
                      MAX_CONTENT_LENGTH=8192, SESSION_COOKIE_SAMESITE='Strict',
                      SESSION_COOKIE_HTTPONLY=True, FAIL_TOOL=False,
                      TRUSTED_HOSTS=['127.0.0.1', 'localhost'])
    with closing(sqlite3.connect(path)) as con:
        con.execute('CREATE TABLE IF NOT EXISTS visits '
                    '(sid TEXT PRIMARY KEY, rev INTEGER NOT NULL, state TEXT NOT NULL)')

    @app.after_request
    def no_cache(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; form-action 'self'"
        return response

    @app.route('/', methods=['GET', 'POST'])
    def home():
        post = request.method == 'POST'
        if post and ('csrf' not in session or request.form.get('csrf') != session['csrf']):
            abort(403, '页面已过期。请重新打开首页。')
        if 'sid' not in session:
            session.update(sid=secrets.token_hex(20), csrf=secrets.token_hex(20))
        sid = session['sid']
        with closing(sqlite3.connect(path, timeout=4)) as con, con:
            if post:
                con.execute('BEGIN IMMEDIATE')
            row = con.execute('SELECT rev,state FROM visits WHERE sid=?', (sid,)).fetchone()
            rev, state = (row[0], json.loads(row[1])) if row else (0, fresh())
            if post:
                if str(rev) != request.form.get('rev'):
                    return redirect('/?old=1', 303)
                action, _, value = request.form.get('action', 'say').partition('|')
                value = value or request.form.get('text', '').strip()
                if len(value) > 180:
                    abort(400, '请分成短句输入。')
                try:
                    step(state, action, value, app.config['FAIL_TOOL'])
                except OSError:
                    con.rollback()
                    return redirect('/?retry=1', 303)
                con.execute('INSERT OR REPLACE INTO visits VALUES (?,?,?)',
                            (sid, rev+1, json.dumps(state, ensure_ascii=False)))
                return redirect('/', 303)
        if request.args.get('old'):
            state['note'] = '页面已经更新，请核对当前安排。没有重复办理。'
        if request.args.get('retry'):
            state['note'] = '模拟工具暂时不可用。原记录未变，请重试或取消。'
        return render_template('index.html', s=state, rev=rev, qs=QUESTIONS, stop=STOP)

    return app


if __name__ == '__main__':
    create_app().run(host='127.0.0.1', port=5050, debug=False)
