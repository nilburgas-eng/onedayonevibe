# Camera: push-in lent + tremolor suau. Ús: python3 nostalgia_cam.py D px py [z0 z1]  (rawvideo rgb24 1080x1920 per stdin/stdout)
import sys, math, numpy as np, cv2
W,H=1080,1920; FS=W*H*3
D=float(sys.argv[1]) if len(sys.argv)>1 else 12.8
Z0=float(sys.argv[4]) if len(sys.argv)>4 else 1.06
Z1=float(sys.argv[5]) if len(sys.argv)>5 else 1.13
P=(float(sys.argv[2]) if len(sys.argv)>2 else 500.0, float(sys.argv[3]) if len(sys.argv)>3 else 900.0)
rd=sys.stdin.buffer; wr=sys.stdout.buffer
n=0
while True:
    buf=rd.read(FS)
    if len(buf)<FS: break
    t=n/30.0
    z=Z0+(Z1-Z0)*min(t/D,1.0)
    sx=1.6*math.sin(t*1.1)+0.35*math.sin(t*3.1)
    sy=1.6*math.cos(t*0.9)+0.35*math.sin(t*3.3)
    ang=0.05*math.sin(t*0.7)
    img=np.frombuffer(buf,np.uint8).reshape(H,W,3)
    M=cv2.getRotationMatrix2D(P,ang,z); M[0,2]+=sx; M[1,2]+=sy
    out=cv2.warpAffine(img,M,(W,H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    wr.write(out.tobytes()); n+=1
wr.flush()
