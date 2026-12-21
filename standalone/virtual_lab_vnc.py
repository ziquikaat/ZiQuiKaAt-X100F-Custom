"""Read-only RFB 3.8/3.7/3.3 view of one dedicated FujiOS Tk window.
No desktop copying, keyboard/mouse injection, clipboard, file transfer or public listener.
"""
import argparse,ctypes,hmac,ipaddress,os,secrets,socket,struct,subprocess,threading,time,zlib
from ctypes import wintypes as W
from pathlib import Path
from PIL import Image
from cryptography.hazmat.decrepit.ciphers.algorithms import TripleDES
from cryptography.hazmat.primitives.ciphers import Cipher,modes
import virtual_lab as vm
from virtual_lab_ui import Lab
import tkinter as tk

user32=ctypes.WinDLL("user32",use_last_error=True)
gdi32=ctypes.WinDLL("gdi32",use_last_error=True)
def api(dll,name,restype,args):
    fn=getattr(dll,name);fn.restype=restype;fn.argtypes=args;return fn
GetAncestor=api(user32,"GetAncestor",W.HWND,[W.HWND,W.UINT])
GetWindowRect=api(user32,"GetWindowRect",W.BOOL,[W.HWND,ctypes.POINTER(W.RECT)])
GetWindowThreadProcessId=api(user32,"GetWindowThreadProcessId",W.DWORD,[W.HWND,ctypes.POINTER(W.DWORD)])
IsWindow=api(user32,"IsWindow",W.BOOL,[W.HWND])
IsIconic=api(user32,"IsIconic",W.BOOL,[W.HWND])
GetDC=api(user32,"GetDC",W.HDC,[W.HWND])
ReleaseDC=api(user32,"ReleaseDC",ctypes.c_int,[W.HWND,W.HDC])
PrintWindow=api(user32,"PrintWindow",W.BOOL,[W.HWND,W.HDC,W.UINT])
CreateCompatibleDC=api(gdi32,"CreateCompatibleDC",W.HDC,[W.HDC])
DeleteDC=api(gdi32,"DeleteDC",W.BOOL,[W.HDC])
SelectObject=api(gdi32,"SelectObject",W.HGDIOBJ,[W.HDC,W.HGDIOBJ])
DeleteObject=api(gdi32,"DeleteObject",W.BOOL,[W.HGDIOBJ])
class BIH(ctypes.Structure):
    _fields_=[("size",W.DWORD),("width",W.LONG),("height",W.LONG),("planes",W.WORD),("bits",W.WORD),("compression",W.DWORD),("image_size",W.DWORD),("xppm",W.LONG),("yppm",W.LONG),("used",W.DWORD),("important",W.DWORD)]
CreateDIBSection=api(gdi32,"CreateDIBSection",W.HBITMAP,[W.HDC,ctypes.POINTER(BIH),W.UINT,ctypes.POINTER(ctypes.c_void_p),W.HANDLE,W.DWORD])
def capture(hwnd):
    pid=W.DWORD();GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
    if not IsWindow(hwnd) or pid.value!=os.getpid() or IsIconic(hwnd):
        raise RuntimeError("Dedicated window missing/minimized; no fallback desktop capture")
    r=W.RECT()
    if not GetWindowRect(hwnd,ctypes.byref(r)):raise RuntimeError("GetWindowRect failed")
    width,height=r.right-r.left,r.bottom-r.top
    if not 100<=width<=2400 or not 100<=height<=1800:raise RuntimeError("invalid capture size")
    screen=GetDC(None);dc=None;bmp=None;old=None
    try:
        dc=CreateCompatibleDC(screen)
        info=BIH();info.size=ctypes.sizeof(BIH);info.width=width;info.height=-height;info.planes=1;info.bits=32
        ptr=ctypes.c_void_p();bmp=CreateDIBSection(dc,ctypes.byref(info),0,ctypes.byref(ptr),None,0)
        if not dc or not bmp or not ptr.value:raise RuntimeError("capture allocation failed")
        old=SelectObject(dc,bmp)
        if not PrintWindow(hwnd,dc,2):raise RuntimeError("PrintWindow failed (no desktop fallback)")
        raw=ctypes.string_at(ptr,width*height*4)
        image=Image.frombytes("RGB",(width,height),raw,"raw","BGRX")
        if all(lo==hi for lo,hi in image.getextrema()):raise RuntimeError("blank window capture")
        return image
    finally:
        if old and dc:SelectObject(dc,old)
        if bmp:DeleteObject(bmp)
        if dc:DeleteDC(dc)
        if screen:ReleaseDC(None,screen)
def readn(sock,n):
    if not 0<=n<=1_048_576:raise ValueError("RFB message bound")
    out=bytearray()
    while len(out)<n:
        part=sock.recv(n-len(out))
        if not part:raise EOFError
        out.extend(part)
    return bytes(out)
def reverse_byte(x):return int(f"{x:08b}"[::-1],2)
def response(password,challenge):
    key=bytes(reverse_byte(x) for x in password.encode("ascii")[:8].ljust(8,b"\0"))
    enc=Cipher(TripleDES(key*3),modes.ECB()).encryptor()
    return enc.update(challenge)+enc.finalize()
PF=(32,24,0,1,255,255,255,16,8,0)
def pixfmt(fmt):return struct.pack(">BBBBHHHBBB3x",*fmt)
def valid_format(fmt):
    bpp,depth,big,true,r,g,b,rs,gs,bs=fmt
    if bpp not in (8,16,32) or not 1<=depth<=bpp or big not in (0,1) or true!=1:return False
    masks=[]
    for maximum,shift in ((r,rs),(g,gs),(b,bs)):
        if not maximum or maximum&(maximum+1) or shift>=bpp or maximum<<shift >= 1<<bpp:return False
        masks.append(maximum<<shift)
    return not(masks[0]&masks[1] or masks[0]&masks[2] or masks[1]&masks[2])
def pixels(img,fmt):
    if fmt==PF:return img.tobytes("raw","BGRX")
    bpp,depth,big,true,r,g,b,rs,gs,bs=fmt
    if not valid_format(fmt):raise ValueError("unsupported pixel format")
    unit=bpp//8;order="big" if big else "little";buf=bytearray(img.width*img.height*unit)
    pos=0
    for red,green,blue in img.getdata():
        val=(red*r//255<<rs)|(green*g//255<<gs)|(blue*b//255<<bs)
        buf[pos:pos+unit]=val.to_bytes(unit,order);pos+=unit
    return bytes(buf)
class ViewServer:
    def __init__(self,hwnd,password,port,stop,firstframe):
        self.hwnd=hwnd;self.password=password;self.port=port;self.stop=stop;self.firstframe=firstframe
        self.ready=threading.Event();self.listener=None;self.conn=None
    def run(self):
        try:
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as listener:
                self.listener=listener;listener.bind(("127.0.0.1",self.port));listener.listen(2);listener.settimeout(.5)
                self.ready.set();print(f"RFB loopback listener 127.0.0.1:{self.port}",flush=True)
                while not self.stop.is_set():
                    try:conn,_=listener.accept()
                    except socket.timeout:continue
                    with conn:
                        self.conn=conn
                        try:self.client(conn)
                        except (OSError,EOFError,ValueError,RuntimeError) as e:
                            print("Viewer disconnected:",str(e)[:120],flush=True)
                            if not self.stop.is_set():time.sleep(.6)
                        finally:self.conn=None
        except OSError as e:print("RFB listener failure:",e,flush=True);self.stop.set()
    def client(self,s):
        s.settimeout(20);s.sendall(b"RFB 003.008\n")
        ver=readn(s,12)
        if ver not in (b"RFB 003.008\n",b"RFB 003.007\n",b"RFB 003.003\n"):raise ValueError("unsupported RFB version")
        legacy=ver.endswith(b"003.003\n")
        if legacy:s.sendall(struct.pack(">I",2))
        else:
            s.sendall(b"\x01\x02")
            if readn(s,1)!=b"\x02":raise ValueError("authentication required")
        challenge=secrets.token_bytes(16);s.sendall(challenge)
        good=hmac.compare_digest(readn(s,16),response(self.password,challenge))
        s.sendall(struct.pack(">I",0 if good else 1))
        if not good:
            if ver==b"RFB 003.008\n":
                msg=b"Invalid temporary password";s.sendall(struct.pack(">I",len(msg))+msg)
            raise ValueError("authentication failed")
        readn(s,1)
        img=capture(self.hwnd);width,height=img.size;name=b"ZiQuiKaAt FujiOS Virtual Lab - VIEW ONLY"
        s.sendall(struct.pack(">HH",width,height)+pixfmt(PF)+struct.pack(">I",len(name))+name)
        fmt=PF;encodings=set();compressor=zlib.compressobj(3);last=0;sent=False
        print("Authenticated viewer connected (view-only)",flush=True)
        while not self.stop.is_set():
            kind=readn(s,1)[0]
            if kind==0:
                readn(s,3);fmt=struct.unpack(">BBBBHHHBBB3x",readn(s,16))
                if not valid_format(fmt):raise ValueError("unsupported requested pixel format")
            elif kind==2:
                readn(s,1);n=struct.unpack(">H",readn(s,2))[0]
                if n>128:raise ValueError("encoding list bound")
                encodings=set(struct.unpack(">"+str(n)+"i",readn(s,n*4)))
            elif kind==3:
                incremental,x,y,w,h=struct.unpack(">BHHHH",readn(s,9))
                if x>=width or y>=height or not w or not h:raise ValueError("invalid framebuffer request")
                w=min(w,width-x);h=min(h,height-y)
                wait=.35-(time.monotonic()-last)
                if wait>0:self.stop.wait(wait)
                img=capture(self.hwnd)
                if img.size!=(width,height):raise RuntimeError("window resized; reconnect viewer")
                raw=pixels(img.crop((x,y,x+w,y+h)),fmt)
                encoding=6 if 6 in encodings else 0
                packet=raw
                if encoding==6:
                    packet=compressor.compress(raw)+compressor.flush(zlib.Z_SYNC_FLUSH)
                    packet=struct.pack(">I",len(packet))+packet
                s.sendall(struct.pack(">BBHHHHHi",0,0,1,x,y,w,h,encoding)+packet)
                last=time.monotonic()
                if not sent:sent=True;self.firstframe.set();print("First framebuffer delivered",flush=True)
            elif kind==4:readn(s,7) # key ignored, no input injection
            elif kind==5:readn(s,5) # pointer ignored
            elif kind==6:
                readn(s,3);n=struct.unpack(">I",readn(s,4))[0];readn(s,n) # clipboard discarded
            else:raise ValueError("unsupported RFB message")
    def close(self):
        self.stop.set()
        if self.conn:
            try:self.conn.shutdown(socket.SHUT_RDWR)
            except OSError:pass
def selftest_client(port,password,done,errors):
    try:
        with socket.create_connection(("127.0.0.1",port),timeout=10) as bad:
            assert readn(bad,12)==b"RFB 003.008\n";bad.sendall(b"RFB 003.008\n")
            assert readn(bad,2)==b"\x01\x02";bad.sendall(b"\x02")
            bad.sendall(response("wrongPWD",readn(bad,16)));assert readn(bad,4)==b"\x00\x00\x00\x01"
            readn(bad,struct.unpack(">I",readn(bad,4))[0])
        with socket.create_connection(("127.0.0.1",port),timeout=10) as s:
            assert readn(s,12)==b"RFB 003.008\n";s.sendall(b"RFB 003.008\n")
            assert readn(s,2)==b"\x01\x02";s.sendall(b"\x02")
            s.sendall(response(password,readn(s,16)));assert readn(s,4)==bytes(4);s.sendall(b"\x01")
            w,h=struct.unpack(">HH",readn(s,4));assert readn(s,16)==pixfmt(PF)
            name=readn(s,struct.unpack(">I",readn(s,4))[0]);assert b"VIEW ONLY" in name
            s.sendall(struct.pack(">BBHi",2,0,1,6));s.sendall(struct.pack(">BBHHHH",3,0,0,0,w,h))
            assert readn(s,4)==b"\x00\x00\x00\x01"
            x,y,ww,hh,enc=struct.unpack(">HHHHi",readn(s,12));assert (x,y,ww,hh,enc)==(0,0,w,h,6)
            size=struct.unpack(">I",readn(s,4))[0];zipdata=readn(s,size)
            raw=zlib.decompressobj().decompress(zipdata);assert len(raw)==w*h*4 and len(set(raw))>10
            s.sendall(struct.pack(">BB2xI",4,1,0xffc0));s.sendall(struct.pack(">BBHH",5,1,5,5))
            print(f"RFB self-test PASS {w}x{h}, authenticated zlib framebuffer, input ignored",flush=True)
    except Exception as e:errors.append(str(e) or type(e).__name__)
    finally:done.set()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--self-test",action="store_true");p.add_argument("--minutes",type=int,default=60);a=p.parse_args()
    if not 1<=a.minutes<=180:raise ValueError("bounded session duration")
    blob=vm.base.read_input(vm.PACK)
    if vm.hashlib.sha256(blob).hexdigest()!=vm.PACK_HASH:raise RuntimeError("recipe pack identity")
    print("Building actual FujiOS ARM virtual camera...",flush=True)
    raw=vm.build_guest(vm.ZIG);camera=vm.VirtualCamera(vm.backend(vm.DEPS),raw,blob)
    try:user32.SetProcessDPIAware()
    except Exception:pass
    root=tk.Tk();lab=Lab(root,camera);root.title("ZiQuiKaAt - FujiOS Virtual Lab - VNC Demo");root.resizable(False,False);root.update_idletasks();root.update()
    hwnd=GetAncestor(root.winfo_id(),2)
    password="".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789") for _ in range(8))
    stop=threading.Event();firstframe=threading.Event();port=15901 if not a.self_test else 15902
    server=ViewServer(hwnd,password,port,stop,firstframe);threading.Thread(target=server.run,daemon=True).start()
    relay=None;demo_started=False;errors=[];done=threading.Event()
    def close():
        server.close();root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    def setup():
        nonlocal relay
        if not server.ready.is_set():
            if stop.is_set():close();return
            root.after(100,setup);return
        if a.self_test:
            threading.Thread(target=selftest_client,args=(port,password,done,errors),daemon=True).start();return
        ip=subprocess.check_output(["tailscale","ip","-4"],text=True).strip()
        if ipaddress.ip_address(ip) not in ipaddress.ip_network("100.64.0.0/10"):raise RuntimeError("Expected private Tailscale IP")
        relay=subprocess.Popen(["tailscale","serve","--tcp=5901",f"tcp://127.0.0.1:{port}"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        def log():
            for line in relay.stdout:print("Tailscale:",line.rstrip(),flush=True)
        threading.Thread(target=log,daemon=True).start()
        print(f"TightVNC Viewer: {ip}::5901",flush=True)
        print(f"Temporary view-only password: {password}",flush=True)
        print("Wait for a viewer; demo begins automatically after first framebuffer.",flush=True)
    def tour():
        actions=[(1,0),(3,0),(2,1),(2,1),(6,1),(5,0),(1,0),(6,3),(4,0)]
        def step(i):
            if i>=len(actions) or stop.is_set():print("ARM guest demo complete",flush=True);return
            lab.send(*actions[i]);print("ARM event",i+1,"result",camera.state["rc"],"selected",camera.state["selected"],"active",camera.state["active"],flush=True)
            root.after(2200,lambda:step(i+1))
        root.after(1800,lambda:step(0))
    def poll():
        nonlocal demo_started
        if stop.is_set():close();return
        if a.self_test and done.is_set():
            if camera.events!=1:errors.append("remote input reached guest")
            close();return
        if not a.self_test and firstframe.is_set() and not demo_started:
            demo_started=True;tour()
        if relay and relay.poll() is not None:
            errors.append("Tailscale forwarder stopped");close();return
        root.after(100,poll)
    root.after(100,setup);root.after(150,poll);root.after(a.minutes*60*1000,close)
    try:root.mainloop()
    finally:
        server.close()
        if relay and relay.poll() is None:
            relay.terminate()
            try:relay.wait(5)
            except subprocess.TimeoutExpired:relay.kill()
    if errors:raise RuntimeError("; ".join(errors))
if __name__=="__main__":main()
