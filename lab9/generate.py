"""Generate controlled fixtures only. Does not write annotations."""
import random
from pathlib import Path
import pymupdf as pdf
from PIL import Image, ImageFilter

def create(i):
    rng = random.Random(984+i)
    kind = (i-1)%3
    x = [36,180,302,444]
    if i==28:
        x.insert(2,240)
    y = 85 + (i%4)*4
    lines = [['Code','Units','Amount']]
    total = 0
    for _ in range(2+i%4):
        price, qty = rng.randint(12,95), rng.randint(2,9)
        total += price*qty
        lines.append([str(rng.randint(1100,9899)),str(qty),str(price*qty)])
    if i==25:
        lines[1][-1]='NA'
    if i==28:
        for j,r in enumerate(lines):
            r.insert(2,'Tax' if not j else '0')
    lines.append(['Total',str(total+int(i==22))])
    end = y+36*len(lines)
    d = pdf.open()
    p = d.new_page(width=480,height=end+56)
    def title(page):
        page.insert_text((36,43),f'Warehouse   /   Order {i:03d}',fontsize=18,color=(.06,.22,.33))
        page.insert_text((36,62),'LINE ITEMS                                      AMOUNTS IN USD',fontsize=9)
    title(p)
    for k in range(len(lines)+1):
        p.draw_line((x[0],y+k*36),(x[-1],y+k*36))
    for j,left in enumerate(x):
        p.draw_line((left,y),(left,end-(36 if 0<j<len(x)-2 else 0)))
    for k,row in enumerate(lines):
        for j,value in enumerate(row):
            a = x[-2] if k==len(lines)-1 and j else x[j]
            p.insert_text((a+15,y+24+k*36),value,fontsize=15,fontname='cour' if i%5==0 else 'helv')
    if kind:
        rect = pdf.Rect(0,75 if kind==2 else 0,480,end+56)
        pix = p.get_pixmap(matrix=pdf.Matrix(2,2),clip=rect,colorspace=pdf.csGRAY)
        im = Image.frombytes('L',(pix.width,pix.height),pix.samples)
        if i%3==0 or i%4==0:
            im=im.resize((im.width//3,im.height//3),Image.Resampling.LANCZOS).resize(im.size,Image.Resampling.BICUBIC)
        if i%4==0:
            im = im.filter(ImageFilter.GaussianBlur(1.05))
        d = pdf.open()
        p = d.new_page(width=480,height=end+56)
        if kind==2:
            title(p)
        import io
        buf = io.BytesIO()
        im.save(buf,'PNG')
        p.insert_image(rect,stream=buf.getvalue())
    d.save(f'pdf/order_{i:02}.pdf',no_new_id=True,deflate=True)

if __name__=='__main__':
    Path('pdf').mkdir(exist_ok=True)
    for num in range(1,31):
        create(num)
