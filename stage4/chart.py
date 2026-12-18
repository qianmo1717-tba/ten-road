from pathlib import Path
import json
from PIL import Image,ImageDraw,ImageFont
def chart(font="msyh.ttc"):
    out=Path(__file__).parent/"results"
    models=json.loads((out/"holdout.json").read_text())["models"]
    im=Image.new("RGB",(1680,560),"white")
    d=ImageDraw.Draw(im)
    def txt(x,y,s,z=26,c="#264059",a="mm"):
        d.text((x,y),s,fill=c,font=ImageFont.truetype(font,z),anchor=a)
    for i,(m,color) in enumerate(zip(models,["#34537B","#B66823","#087E79"])):
        x=84+550*i
        y=448
        edge=360
        txt(x+edge/2,36,f"M{i}    ECE {m['ECE']:.5f}",32,color)
        for j in range(5):
            n=j*edge/4
            d.line((x+n,y,x+n,y-edge),fill="#dfe6ec",width=2)
            d.line((x,y-n,x+edge,y-n),fill="#dfe6ec",width=2)
            txt(x+n,y+32,f"{j*25}% ",22)
            txt(x-13,y-n,f"{j*25}%",22,a="rm")
        d.line((x,y,x+edge,y-edge),fill="#98ABBE",width=3)
        for _,n,p,q in m["bins"]:
            X=x+p*edge
            Y=y-q*edge
            r=6+min(11,n**.3)
            d.ellipse((X-r,Y-r,X+r,Y+r),fill=color)
        txt(x+edge/2,530,"平均置信度",25)
    im.save(out/"calibration.png")
if __name__=="__main__":chart()
