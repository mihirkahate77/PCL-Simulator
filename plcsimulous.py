
import socket
import time
import random
import threading
import csv
import io
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.parse

PLC_IP = "127.0.0.1"
PLC_PORT = 3000
LANE = "MA02"

sock = None
continuous = False
tid_counter = 151


def send(sock, msg):
    print(">>", msg)
    sock.sendall((msg + "\n").encode())
    time.sleep(0.4)


# ===== ORIGINAL LOGIC (UNCHANGED) =====
def simulate_shipment(sock, tid):
    sid = f"{random.randint(1,9999):04d}"
    did = f"{random.randint(1,9999):04d}"
    wid = f"{random.randint(1,9999):04d}"

    barcode = f"1001200130{random.randint(10,99)}"

    length = random.randint(200, 400)
    breadth = random.randint(200, 400)
    height = random.randint(200, 400)

    volume = length * breadth * height
    real_volume = volume - random.randint(1000, 5000)

    parcel_seq = f"{random.randint(1,9):05d}"
    weight = f"+{random.uniform(0.5,5.0):.3f}"

    send(sock, f"{LANE},{tid:04d},PB,FL01,S,{sid},{barcode}")

    send(
        sock,
        f"{LANE},{tid:04d},PD,{did},"
        f"{length:05d},{breadth:05d},{height:05d},"
        f"{volume:08d},{real_volume:08d},{parcel_seq},,"
        f"PW,{wid},{weight},"
    )


# ===== CONTINUOUS MODE =====
def continuous_sender():
    global tid_counter, continuous
    while continuous:
        simulate_shipment(sock, tid_counter)
        tid_counter += 1
        time.sleep(1)


# ===== MANUAL SHIPMENT =====
def manual_shipment(barcode, length, breadth, height, weight):
    global tid_counter

    sid = "0001"
    did = "0001"
    wid = "0001"

    volume = int(length) * int(breadth) * int(height)
    real_volume = volume - 2000
    parcel_seq = "00001"
    weight = f"+{float(weight):.3f}"

    send(sock, f"{LANE},{tid_counter:04d},PB,FL01,S,{sid},{barcode}")

    send(
        sock,
        f"{LANE},{tid_counter:04d},PD,{did},"
        f"{int(length):05d},{int(breadth):05d},{int(height):05d},"
        f"{volume:08d},{real_volume:08d},{parcel_seq},,"
        f"PW,{wid},{weight},"
    )

    tid_counter += 1


# ===== CSV SHIPMENT SUPPORT (NEW) =====
def csv_shipments(csv_bytes):
    try:
        csv_text = csv_bytes.decode("utf-8")
        reader = csv.DictReader(io.StringIO(csv_text))

        for row in reader:
            manual_shipment(
                barcode=row["barcode"],
                length=row["length"],
                breadth=row["breadth"],
                height=row["height"],
                weight=row["weight"]
            )
            print(f"📄 CSV shipment sent → {row}")
            time.sleep(0.5)

    except Exception as e:
        print("❌ CSV ERROR:", e)


# ===== CALIBRATION BOX =====
def calibration_box():
    manual_shipment(
        barcode="1234567890123",
        length=400,
        breadth=300,
        height=200,
        weight=0.28
    )


# ===== HTTP DASHBOARD =====
class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global continuous

        if self.path == "/" or self.path == "/dashboard.html":
            with open("dashboard.html", "rb") as f:
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(f.read())
            return

        parsed = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/start":
            if not continuous:
                continuous = True
                threading.Thread(target=continuous_sender, daemon=True).start()
                print("▶ Continuous shipment STARTED")

        elif parsed.path == "/stop":
            continuous = False
            print("⏹ Continuous shipment STOPPED")

        elif parsed.path == "/manual":
            manual_shipment(
                q["barcode"][0],
                q["l"][0],
                q["b"][0],
                q["h"][0],
                q["w"][0],
            )
            print("📦 Manual shipment sent")

        elif parsed.path == "/calibration":
            calibration_box()
            print("🧪 Calibration box sent")

        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")

    def do_POST(self):
        if self.path == "/upload":
            length = int(self.headers["Content-Length"])
            data = self.rfile.read(length)

            threading.Thread(
                target=csv_shipments,
                args=(data,),
                daemon=True
            ).start()

            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"CSV processing started")


# ===== MAIN =====
def main():
    global sock
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((PLC_IP, PLC_PORT))
    print("✅ Connected to appdevice-interface")

    server = HTTPServer(("localhost", 8080), DashboardHandler)
    print("🌐 Dashboard running at http://localhost:8080")
    server.serve_forever()


if __name__ == "__main__":
    main()
