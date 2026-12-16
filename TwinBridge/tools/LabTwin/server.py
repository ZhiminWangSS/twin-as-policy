"""Local-only Lab Twin. Python 3.9+, no site-packages required on the computer."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import base64, collections, json, os, pathlib, signal, subprocess, sys, threading, time
from urllib.parse import urlparse
from queue import Queue, Empty, Full
ROOT=pathlib.Path(__file__).resolve().parent
WEB=ROOT/'web'
PORT=8795
HOST='127.0.0.1'
URL='http://%s:%d'%(HOST,PORT)
SSH=['ssh','-T','-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=5',
     '-o','ServerAliveInterval=4','-o','ServerAliveCountMax=2','--',os.getenv('GO2_SSH','')]
payload=base64.b64encode((ROOT/'reader.py').read_bytes()).decode()
cmd=SSH+['OPENBLAS_NUM_THREADS=1 python3 -B -u -c "import base64;exec(base64.b64decode(\'%s\'))"'%payload]
clients=set()
lock=threading.Lock()
stop=threading.Event()
pic=(0,b'')
want_pic=0.
last_msg=0.
def post(line):
    packet=b'data: '+line.rstrip()+b'\n\n'
    with lock:
        for q in clients:
            try:q.put_nowait(packet)
            except Full:
                try:q.get_nowait()
                except Empty:pass
                q.put_nowait(packet)
def read(p):
    global pic,last_msg
    for line in p.stdout:
        if not line.startswith(b'["') or len(line)>2200000:continue
        last_msg=time.monotonic()
        if line.startswith(b'["J",'):
            if last_msg<want_pic:
                pic=(last_msg,base64.b64decode(json.loads(line)[1]))
        elif line[2:3] in [b'O',b'S',b'C',b'H']:
            post(line)
def relay():
    global pic,last_msg
    while not stop.is_set():
        if not clients or not SSH[-1]:stop.wait(.3);continue
        p=None
        try:
            post(b'["R"]')
            last_msg=active=time.monotonic()
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=-1)
            th=threading.Thread(target=read,args=(p,),daemon=True)
            th.start()
            while not stop.is_set() and p.poll() is None:
                now=time.monotonic()
                if clients: active=now
                if now-active>8 or now-last_msg>10:break
                if now>want_pic:pic=(0,b'')
                p.stdin.write(b'pano\n' if now<want_pic and clients else b'poll\n')
                p.stdin.flush()
                stop.wait(.5)
        except (OSError,ValueError) as e:print(type(e).__name__,flush=True)
        finally:
            if p:
                try:p.stdin.close()
                except OSError:pass
                try:p.wait(3)
                except subprocess.TimeoutExpired:
                    p.terminate()
                    try:p.wait(2)
                    except subprocess.TimeoutExpired:p.kill();p.wait()
                th.join(1)
            pic=(0,b'')
            post(b'["D"]')
        stop.wait(3)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def headers_for(self,mime,size=None):
        self.send_response(200)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        if size is not None:self.send_header('Content-Length',str(size))
        self.end_headers()
    def do_GET(self):
        global want_pic
        if (self.headers.get('Host')!=URL[7:] or self.headers.get('Origin',URL)!=URL or
            self.headers.get('Sec-Fetch-Site','none') not in ('same-origin','none') and self.path!='/'):
            return self.send_error(403)
        path=urlparse(self.path).path
        try:
            if path=='/events':
                self.headers_for('text/event-stream')
                self.connection.settimeout(5)
                q=Queue(maxsize=90)
                with lock:clients.add(q)
                try:
                    while not stop.is_set():
                        try:packet=q.get(timeout=1)
                        except Empty:packet=b': idle\n\n'
                        self.wfile.write(packet)
                finally:
                    with lock:clients.discard(q)
                return
            if path=='/pano.jpg':
                if self.headers.get('X-Twin-Preview')!='local':return self.send_error(403)
                want_pic=time.monotonic()+1.1
                when,data=pic
                if time.monotonic()-when>1.5 or not data:
                    self.send_response(204);self.end_headers();return
                self.headers_for('image/jpeg',len(data));self.wfile.write(data);return
            if path=='/':path='/index.html'
            if path not in ('/app.js','/index.html','/style.css','/three.js','/OrbitControls.js','/model.js','/RoundedBoxGeometry.js','/replay.json'):
                return self.send_error(404)
            f=WEB/path[1:];data=f.read_bytes()
            self.headers_for({'.js':'text/javascript','.html':'text/html; charset=utf-8','.css':'text/css','.json':'application/json'}[f.suffix],len(data))
            self.wfile.write(data)
        except (ConnectionError,TimeoutError):pass
if __name__=='__main__':
    try:httpd=ThreadingHTTPServer((HOST,PORT),Handler)
    except OSError:sys.exit('无法监听 '+URL+'，请检查是否已启动。')
    signal.signal(signal.SIGTERM,lambda *_:stop.set())
    signal.signal(signal.SIGINT,lambda *_:stop.set())
    worker=threading.Thread(target=relay,daemon=True);worker.start()
    httpd.timeout=.4
    print('Go2 · SHADOW   '+URL+'   Ctrl+C 关闭',flush=True)
    if '--open' in sys.argv:
        import webbrowser
        webbrowser.open(URL)
    try:
        while not stop.is_set():httpd.handle_request()
    finally:
        stop.set();httpd.server_close();worker.join(7)
