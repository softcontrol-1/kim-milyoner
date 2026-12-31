# Kim Milyoner Olmak İstemez? - tablet bağlantı sunucusu
# Çalıştırma: bu dosya, index.html ve sorular.txt aynı klasörde olsun, sonra:  python sunucu.py
# Ek kütüphane gerekmez, sadece Python 3.
import json, os, socket, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

PORT = 8000
KLASOR = os.path.dirname(os.path.abspath(__file__))
son_durum = b'{}'          # sunucu ekranının en son gönderdiği durum
kosul = threading.Condition()
surum = 0                  # her yeni durumda bir artar


class Isleyici(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass  # her istek için konsolu doldurmasın

    def do_GET(self):
        yol = self.path.split('?')[0]
        if yol in ('/', '/index.html', '/tablet'):
            with open(os.path.join(KLASOR, 'index.html'), 'rb') as f:
                veri = f.read()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(veri)
        elif yol == '/sorular.txt':
            yol_txt = os.path.join(KLASOR, 'sorular.txt')
            if not os.path.exists(yol_txt):
                self.send_error(404)
                return
            with open(yol_txt, 'rb') as f:
                veri = f.read()
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(veri)
        elif yol.startswith('/sesler/'):
            ad = os.path.basename(yol)               # sadece dosya adı, klasör dışına çıkılamaz
            yol_ses = os.path.join(KLASOR, 'sesler', ad)
            turler = {'.mp3': 'audio/mpeg', '.wav': 'audio/wav', '.ogg': 'audio/ogg'}
            uzanti = os.path.splitext(ad)[1].lower()
            if uzanti not in turler or not os.path.isfile(yol_ses):
                self.send_error(404)
                return
            with open(yol_ses, 'rb') as f:
                veri = f.read()
            self.send_response(200)
            self.send_header('Content-Type', turler[uzanti])
            self.send_header('Content-Length', str(len(veri)))
            self.end_headers()
            self.wfile.write(veri)
        elif yol == '/events':
            self.olaylar()
        else:
            self.send_error(404)

    def olaylar(self):
        # Server-Sent Events: tablet bu bağlantıyı açık tutar, her değişiklikte yeni durum gönderilir
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        gordugu = -1
        try:
            while True:
                with kosul:
                    kosul.wait_for(lambda: surum != gordugu, timeout=15)
                    if surum == gordugu:
                        veri = None
                    else:
                        gordugu, veri = surum, son_durum
                if veri is None:
                    self.wfile.write(b': canli\n\n')      # bağlantı kopmasın diye boş mesaj
                else:
                    self.wfile.write(b'data: ' + veri + b'\n\n')
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    def do_POST(self):
        global son_durum, surum
        uzunluk = int(self.headers.get('Content-Length', 0))
        veri = self.rfile.read(uzunluk)
        if self.path == '/sorular':
            # sayfadaki "Soru listesi" penceresinden kaydedilen metni dosyaya yazar (önce yedek alır)
            yol_txt = os.path.join(KLASOR, 'sorular.txt')
            if os.path.exists(yol_txt):
                os.replace(yol_txt, os.path.join(KLASOR, 'sorular_yedek.txt'))
            with open(yol_txt, 'wb') as f:
                f.write(veri)
            self.send_response(204)
            self.end_headers()
            return
        if self.path != '/state':
            self.send_error(404)
            return
        try:
            json.loads(veri)
        except ValueError:
            self.send_error(400)
            return
        with kosul:
            son_durum = veri.replace(b'\n', b' ')
            surum += 1
            kosul.notify_all()
        self.send_response(204)
        self.end_headers()


def yerel_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))   # paket gitmez, sadece hangi ağ kartının kullanıldığını öğrenir
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return '127.0.0.1'


if __name__ == '__main__':
    ip = yerel_ip()
    print('=' * 60)
    print(' Kim Milyoner Olmak İstemez? sunucusu çalışıyor')
    print()
    print(' Sunucu (senin bilgisayarın):  http://localhost:%d' % PORT)
    print(' Tablet (aynı Wi-Fi):          http://%s:%d/?tablet' % (ip, PORT))
    print()
    print(' Kapatmak için bu pencerede Ctrl + C')
    print('=' * 60)
    ThreadingHTTPServer(('0.0.0.0', PORT), Isleyici).serve_forever()
