"""Every automatic drawing on one picture.   sheet.py OUT.jpg [name name ...]"""
import base64, json, os, re, sys, tempfile
import cv2, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import edit
out = os.path.abspath(sys.argv[1]); js = open(os.path.join(HERE, "auto.js")).read(); os.chdir(tempfile.mkdtemp()); os.makedirs("k")
open("k/fps.json", "w").write("30"); open("words.json", "w").write("[]")
open("scenes.js", "w").write('const AUTO={keep:[[0,400]],kevin:[],crops:[],sfx:[],scenes:[{kind:"type",a:0,b:400,bg:"cream",text:[]}]};' + js + '''
let SET=0,ONLY=%s;const NM=()=>(ONLY.length?ONLY:Object.keys(D));scene=function(s){x.fillStyle="#F3EAD5";x.fillRect(0,0,W,H);NM().slice(SET*24,SET*24+24).forEach((q,i)=>{x.save();x.translate(135+(i%%4)*270,160+Math.floor(i/4)*320);x.scale(.36,.36);D[q](1.6);x.restore();x.font="600 26px Barlow";x.fillStyle=INK;x.fillText(q,20+(i%%4)*270,300+Math.floor(i/4)*320)})};''' % json.dumps(sys.argv[2:]))
with edit.Page() as g:
    n = g.evaluate("NM().length"); I = [cv2.imdecode(np.frombuffer(base64.b64decode(g.evaluate(f"(SET={i},frame(1))")), np.uint8), 1) for i in range(-(-n // 24))]
cv2.imwrite(out, cv2.resize(np.hstack(I), None, fx=.85, fy=.85, interpolation=cv2.INTER_AREA)); print(n, "drawings ->", out)
