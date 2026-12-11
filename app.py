"""Qadam CRM. Оқу стенді, Python 3.10+."""
import json,sqlite3,os,webbrowser
from pathlib import Path
from datetime import date,timedelta
from http.server import BaseHTTPRequestHandler,HTTPServer
from contextlib import closing
ROOT=Path(__file__).resolve().parent
DB=os.getenv('QADAM_DB',str(ROOT/'qadam.db'))
STAGES=['Жаңа','Ұсыныс','Келіссөз','Сәтті','Бас тартты']

def connect():
    db=sqlite3.connect(DB)
    db.row_factory=sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db

def setup():
    with closing(connect()) as db,db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS client(id INTEGER PRIMARY KEY,name TEXT NOT NULL,code TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS deal(id INTEGER PRIMARY KEY,client_id INTEGER NOT NULL REFERENCES client(id),
        title TEXT NOT NULL,amount INTEGER NOT NULL CHECK(amount>0),stage TEXT NOT NULL,owner TEXT NOT NULL,due TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY,deal_id INTEGER NOT NULL REFERENCES deal(id),
        stage TEXT NOT NULL,created TEXT DEFAULT CURRENT_TIMESTAMP);
        """)

def snapshot():
    with closing(connect()) as db:
        result={k:[dict(row) for row in db.execute('SELECT * FROM '+k+' ORDER BY id DESC')] for k in ('client','deal','event')}
        result.update(today=date.today().isoformat(),stages=STAGES)
        return result

def save(data):
    def field(key):
        val=str(data.get(key,'')).strip()
        if not 1<=len(val)<=80: raise ValueError('Өрісті толтырыңыз. Ең көбі 80 таңба.')
        return val
    with closing(connect()) as db,db:
        op=data.get('op')
        if op=='client':
            db.execute('INSERT INTO client(name,code) VALUES(?,?)',(field('name'),field('code').upper()))
            return
        if op=='deal':
            amount=int(field('amount'))
            if not 0<amount<=10**10: raise ValueError('Сома 1 мен 10 млрд теңге арасында болуы керек.')
            due=date.fromisoformat(field('due')).isoformat()
            stage=STAGES[0]
            key=db.execute('INSERT INTO deal(client_id,title,amount,stage,owner,due) VALUES(?,?,?,?,?,?)',
                (int(field('client_id')),field('title'),amount,stage,field('owner'),due)).lastrowid
        elif op=='stage':
            stage=field('stage')
            if stage not in STAGES: raise ValueError('Кезең белгісіз.')
            key=int(field('id'))
            if not db.execute('UPDATE deal SET stage=? WHERE id=? AND stage<>?',(stage,key,stage)).rowcount:
                raise ValueError('Мәміле табылмады немесе кезең өзгермеді.')
        else: raise ValueError('Әрекет белгісіз.')
        db.execute('INSERT INTO event(deal_id,stage) VALUES(?,?)',(key,stage))

def demo():
    if snapshot()['client']: return
    for i,(name,title,amount,offset,stage) in enumerate([
        ('Арқа','Кеңсе жиһазы',420000,2,1),('Өркен','Сөрелер',185000,-1,2),
        ('Самал','Жұмыс үстелі',95000,0,3),('Бұлақ','Қабылдау орны',310000,3,0)]):
        save(dict(op='client',name=name,code=f'K-10{i}'))
        save(dict(op='deal',client_id=i+1,title=title,amount=amount,owner=['Аян','Дана'][i%2],
                  due=str(date.today()+timedelta(days=offset))))
        if stage: save(dict(op='stage',id=i+1,stage=STAGES[stage]))

class Handler(BaseHTTPRequestHandler):
    def reply(self,data,status=200):
        page=isinstance(data,bytes)
        payload=data if page else json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',('text/html' if page else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)
    def do_GET(self):
        if self.path=='/': self.reply((ROOT/'index.html').read_bytes())
        elif self.path=='/api': self.reply(snapshot())
        else: self.send_error(404)
    def do_POST(self):
        if self.path!='/api' or self.headers.get_content_type()!='application/json':
            return self.send_error(400)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<=8192: raise ValueError('Сұрау көлемі жарамсыз.')
            obj=json.loads(self.rfile.read(n))
            if not isinstance(obj,dict): raise ValueError('Пішім жарамсыз.')
            save(obj)
            self.reply(snapshot())
        except sqlite3.IntegrityError:
            self.reply({'error':'Клиент коды қайталанды немесе клиент табылмады.'},400)
        except (ValueError,OverflowError) as e:
            self.reply({'error':str(e)},400)

if __name__=='__main__':
    new=not Path(DB).exists()
    setup()
    if new: demo()
    with HTTPServer(('127.0.0.1',8765),Handler) as server:
        print('http://127.0.0.1:8765  |  Тоқтату үшін Ctrl+C')
        if not os.getenv('NO_BROWSER'): webbrowser.open('http://127.0.0.1:8765')
        server.serve_forever()
