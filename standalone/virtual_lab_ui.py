"""Host-side display/input peripheral; no camera or ISP access."""
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageDraw, ImageEnhance, ImageOps, ImageTk
from recipe_pack import FILMS, WB, DR
from virtual_lab import RESULT

BG="#10171d"; PANEL="#192329"; TEXT="#eef1ef"; MUTED="#a5b6b8"; ACCENT="#9fd5bf"; SELECT="#31534c"
FONT=("Segoe UI",11)
def calibration():
    img=Image.new("RGB",(720,480),"#aaa5a1");d=ImageDraw.Draw(img)
    d.rectangle((0,0,720,68),fill="#202c35")
    d.text((28,22),"VIRTUAL SENSOR / COLOR TARGET",fill="#ffffff")
    colors=("#b55a45","#dfab80","#7b9aab","#678e4e","#d0c65a","#856b99","#46a5a0","#d9d4c9","#332d30","#f1f1ef","#d59038","#606d91")
    for i,c in enumerate(colors):
        x=20+(i%4)*175;y=85+(i//4)*99;d.rectangle((x,y,x+157,y+83),fill=c)
    for i in range(12):
        g=round(i*255/11);x=20+i*56;d.rectangle((x,397,x+53,455),fill=(g,g,g))
    return img
def transform(source,fields):
    # Illustrative RGB transform, intentionally not a Fujifilm ISP model.
    film,wb,dr,grain,h,s,color,sharp,nr,red,blue,kl,kh=fields
    img=ImageOps.fit(source.convert("RGB"),(540,360))
    if film>=6:
        gray=ImageOps.grayscale(img)
        img=ImageOps.colorize(gray,"#221b13","#f3e6cf") if film==6 else gray.convert("RGB")
    else:
        sat=(1.0,.86,1.28,.82,1.08,.73)[min(film,5)]
        img=ImageEnhance.Color(img).enhance(max(.15,sat+(color-8)*.09))
        channels=img.split();r=(red-9)*4;b=(blue-9)*4
        img=Image.merge("RGB",(channels[0].point(lambda x:max(0,min(255,x+r))),channels[1],channels[2].point(lambda x:max(0,min(255,x+b)))))
    img=ImageEnhance.Contrast(img).enhance(max(.4,1+(h+s-16)*.045))
    return img
class Lab:
    def __init__(self,root,camera):
        self.root=root;self.camera=camera;self.source=calibration();self.names={};self.image=None
        root.title("ZiQuiKaAt • FujiOS Virtual Lab");root.geometry("1130x785");root.minsize(1000,735);root.configure(bg=BG)
        top=tk.Frame(root,bg=BG);top.pack(fill="x",padx=24,pady=(19,8))
        tk.Label(top,text="ZiQuiKaAt / FujiOS",fg=TEXT,bg=BG,font=("Segoe UI Semibold",24)).pack(side="left")
        tk.Label(top,text="X100F 2.12   •   ARM VIRTUAL LAB",fg=ACCENT,bg=BG,font=("Segoe UI",11,"bold")).pack(side="right",pady=12)
        tk.Label(root,text="Mô phỏng mã ARM của FujiOS · Thiết bị ngoại vi ảo · Không kết nối máy ảnh",font=FONT,fg=MUTED,bg=BG,anchor="w").pack(fill="x",padx=24)
        body=tk.Frame(root,bg=BG);body.pack(fill="both",expand=True,padx=24,pady=14);body.columnconfigure(0,weight=5);body.columnconfigure(1,weight=3);body.rowconfigure(0,weight=1)
        left=tk.Frame(body,bg=PANEL,padx=16,pady=15);left.grid(row=0,column=0,sticky="nsew",padx=(0,10))
        right=tk.Frame(body,bg=PANEL,padx=16,pady=15);right.grid(row=0,column=1,sticky="nsew")
        self.header=tk.Label(left,text="",font=("Segoe UI Semibold",18),fg=TEXT,bg=PANEL,anchor="w");self.header.pack(fill="x")
        self.preview=tk.Label(left,bg="#080d10",bd=0);self.preview.pack(fill="x",pady=(12,8))
        self.info=tk.Label(left,text="",font=FONT,fg=MUTED,bg=PANEL,justify="left",anchor="w");self.info.pack(fill="x")
        self.detail=tk.Label(left,text="",font=("Segoe UI",11),fg=TEXT,bg=PANEL,justify="left",anchor="w");self.detail.pack(fill="x",pady=(12,0))
        filebar=tk.Frame(left,bg=PANEL);filebar.pack(fill="x",pady=(12,0))
        self.button(filebar,"Mở ảnh mẫu",self.choose_image).pack(side="left",padx=(0,8))
        self.button(filebar,"Bảng test màu",self.restore_chart).pack(side="left")
        tk.Label(left,text="Màu xem trước là xấp xỉ RGB, không phải JPEG/ISP X100F.",fg=MUTED,bg=PANEL,font=("Segoe UI",10),anchor="w").pack(fill="x",pady=(10,0))
        tk.Label(right,text="Recipe Library",fg=TEXT,bg=PANEL,font=("Segoe UI Semibold",18),anchor="w").pack(fill="x")
        self.count=tk.Label(right,text="",fg=MUTED,bg=PANEL,font=FONT,anchor="w");self.count.pack(fill="x",pady=(2,10))
        self.rows=tk.Frame(right,bg=PANEL);self.rows.pack(fill="x")
        self.row_buttons=[]
        for i in range(7):
            b=self.button(self.rows,"",lambda i=i:self.select_row(i),align="w");b.pack(fill="x",pady=2);self.row_buttons.append(b)
        quick=tk.Frame(right,bg=PANEL);quick.pack(fill="x",pady=(12,5))
        for i,t in enumerate(("Tự nhiên","Ấm","Film cổ","Đen trắng")):
            btn=self.button(quick,t,lambda i=i:self.send(6,i));btn.grid(row=i//2,column=i%2,sticky="ew",padx=3,pady=3)
            quick.columnconfigure(i%2,weight=1)
        nav=tk.Frame(right,bg=PANEL);nav.pack(fill="x",pady=6)
        for i,(label,op,arg) in enumerate((("‹ Trang",2,2),("↑",2,0),("↓",2,1),("Trang ›",2,3))):
            self.button(nav,label,lambda o=op,a=arg:self.send(o,a)).grid(row=0,column=i,sticky="ew",padx=2);nav.columnconfigure(i,weight=1)
        actions=tk.Frame(right,bg=PANEL);actions.pack(fill="x",pady=(4,0))
        for i,(label,op,arg) in enumerate((("Fn3 / Mở",1,0),("Xem trước",3,0),("OK / Áp dụng",4,0),("Back",5,0))):
            self.button(actions,label,lambda o=op,a=arg:self.send(o,a),primary=op==4).grid(row=i//2,column=i%2,sticky="ew",padx=3,pady=3);actions.columnconfigure(i%2,weight=1)
        self.status=tk.Label(root,fg=ACCENT,bg=BG,text="",font=("Segoe UI",11),anchor="w",justify="left");self.status.pack(fill="x",padx=24,pady=(0,6))
        tk.Label(root,text="F3: mở   •   ↑ ↓: đổi filter   •   PgUp/PgDn: trang   •   Enter: áp dụng   •   Esc: quay lại",fg=MUTED,bg=BG,font=("Segoe UI",10),anchor="w").pack(fill="x",padx=24,pady=(0,13))
        for key,op,arg in (("<F3>",1,0),("<Up>",2,0),("<Down>",2,1),("<Prior>",2,2),("<Next>",2,3),("<Home>",2,4),("<End>",2,5),("<Return>",4,0),("<Escape>",5,0),("<space>",3,0)):
            root.bind(key,lambda e,o=op,a=arg:self.send(o,a))
        self.refresh()
    def button(self,parent,text,command,primary=False,align="center"):
        return tk.Button(parent,text=text,command=command,anchor=align,bg=ACCENT if primary else "#2b393f",fg=BG if primary else TEXT,activebackground="#527a6d",activeforeground=TEXT,relief="flat",bd=0,font=FONT,padx=10,pady=6,cursor="hand2",highlightthickness=0)
    def send(self,op,arg=0):
        try:self.camera.event(op,arg);self.refresh()
        except Exception as exc:messagebox.showerror("Virtual Lab",str(exc),parent=self.root)
        return "break"
    def select_row(self,index):
        s=self.camera.state
        if index>=len(s["rows"]):return
        current=next((i for i,r in enumerate(s["rows"]) if r["highlight"]),None)
        if current is None:return
        if current==index:self.send(3);return
        for _ in range(abs(current-index)):
            self.camera.event(2,1 if index>current else 0)
        self.refresh()
    def refresh(self):
        s=self.camera.state
        for r in s["rows"]:self.names[r["id"]]=r["name"]
        ident=s["selected"] if s["preview"] else s["active"]
        actual=s["candidate"][1:14] if s["preview"] else s["fields"]
        name=self.names.get(ident,f"Preset {ident:03}" if ident else "Màu mặc định")
        self.header.configure(text=("Preview  •  " if s["preview"] else "Shooting  •  ")+name)
        self.image=ImageTk.PhotoImage(transform(self.source,actual));self.preview.configure(image=self.image)
        mode=FILMS[actual[0]] if actual[0]<len(FILMS) else "?";wb=WB[actual[1]] if actual[1]<len(WB) else "?"
        dr=DR[actual[2]] if actual[2]<len(DR) else "?"
        self.info.configure(text=f"ISO {s['iso']}    |    Film: {mode}    |    DR {dr}")
        color_text="—" if actual[6]==255 else f"{actual[6]-8:+d}"
        self.detail.configure(text=f"WB {wb}   R {actual[9]-9:+d} / B {actual[10]-9:+d}\nHighlight {actual[4]-8:+d}   Shadow {actual[5]-8:+d}   Color {color_text}")
        self.count.configure(text=f"{s['position']} / {s['count']} preset" if s["opened"] else "107 preset · Nhấn Fn3 để mở")
        for i,b in enumerate(self.row_buttons):
            if i<len(s["rows"]):
                r=s["rows"][i];b.configure(text=f"{'●' if r['highlight'] else ' '}  {r['id']:03}   {r['name'][:34]}{'…' if len(r['name'])>34 else ''}",state="normal",bg=SELECT if r["highlight"] else "#26343a",fg=TEXT)
            else:b.configure(text="—",state="disabled",bg=PANEL)
        self.status.configure(text=f"ARM guest: {RESULT.get(s['rc'],str(s['rc']))}   •   {self.camera.events} events   •   {s['writes']} active-state writes",fg="#ffa397" if s["locked"] else ACCENT)
    def choose_image(self):
        path=filedialog.askopenfilename(parent=self.root,title="Chọn ảnh mẫu tại máy",filetypes=[("Ảnh","*.jpg *.jpeg *.png *.bmp"),("Mọi tệp","*.*")])
        if not path:return
        try:
            with Image.open(path) as img:self.source=ImageOps.exif_transpose(img).convert("RGB")
            self.refresh()
        except Exception as exc:messagebox.showerror("Không mở được ảnh",str(exc),parent=self.root)
    def restore_chart(self):self.source=calibration();self.refresh()
def run(camera,smoke=False):
    root=tk.Tk()
    if smoke:root.withdraw()
    lab=Lab(root,camera)
    if smoke:
        root.update_idletasks();lab.send(1)
        assert lab.count.cget("text")=="1 / 107 preset" and camera.state["selected"]==1
        lab.select_row(1);assert camera.state["selected"]==2 and camera.state["preview"] and camera.state["writes"]==0
        lab.send(5);assert camera.state["shooting"] and camera.state["writes"]==0
        lab.send(1);lab.send(6,3);assert camera.state["selected"]==7 and camera.state["preview"]
        lab.send(4);root.update_idletasks()
        assert camera.state["rc"]==3 and camera.state["shooting"] and camera.state["active"]==7
        print("Virtual Lab UI smoke PASS (hidden Tk window, real ARM events)",flush=True)
        root.destroy()
    else:root.mainloop()
