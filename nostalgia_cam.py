# Camera: zoom progressiu cap a la pantalla + tremolor suau.
# Us: python3 nostalgia_cam.py D cx cy tx ty z0 z1   (rawvideo rgb24 1080x1920 per stdin/stdout)
#   (cx,cy) = centre de la pantalla a l'escena; (tx,ty) = on volem el centre de la pantalla al final; z0->z1 = zoom
import sys, math, numpy as np, cv2
W, H = 1080, 1920
FS = W * H * 3
D = float(sys.argv[1])
cx, cy, tx, ty = (float(v) for v in sys.argv[2:6])
Z0, Z1 = float(sys.argv[6]), float(sys.argv[7])
rd = sys.stdin.buffer
wr = sys.stdout.buffer
n = 0
while True:
    buf = rd.read(FS)
    if len(buf) < FS:
        break
    t = n / 30.0
    u = min(t / D, 1.0)
    e = u * u * (3 - 2 * u)          # entra i surt suau
    z = Z0 + (Z1 - Z0) * e
    sx = 1.6 * math.sin(t * 1.1) + 0.35 * math.sin(t * 3.1)
    sy = 1.6 * math.cos(t * 0.9) + 0.35 * math.sin(t * 3.3)
    ang = 0.05 * math.sin(t * 0.7)
    img = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    M = cv2.getRotationMatrix2D((cx, cy), ang, z)
    M[0, 2] += sx + (tx - cx) * e
    M[1, 2] += sy + (ty - cy) * e
    out = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    wr.write(out.tobytes())
    n += 1
wr.flush()
