import ctypes as c
import ipaddress, threading, queue, os, sys, json, webbrowser
from pathlib import Path
from collections import Counter


base=Path(__file__).parent
if not getattr(sys,'frozen',False):
    sys.path.extend([str(base/'stun_lib'),str(base/'stun_city')])
    base=base/'stun_city'
import dpkt, maxminddb
db=maxminddb.open_database(str(base/'city.mmdb'))
cities,borders,lakes=json.loads((base/'atlas.json').read_text())
world=[]
for feature in json.loads((base/'50m_admin_0_countries.json').read_text(encoding='utf8'))['features']:
    g=feature['geometry']
    polygons=g['coordinates'] if g['type']=='MultiPolygon' else [g['coordinates']]
    world.append((feature['properties']['ISO_A2'],[p[0] for p in polygons]))

def decode(raw,link):
    try:
        if link==1: ip=dpkt.ethernet.Ethernet(raw).data
        else:
            offsets={0:4,101:0,12:0,113:16,276:20,228:0,229:0}
            if link not in offsets: raise RuntimeError(f'Unsupported link type {link}')
            b=raw[offsets[link]:]
            ip=dpkt.ip6.IP6(b) if b[0]>>4==6 else dpkt.ip.IP(b)
        if not isinstance(ip.data,dpkt.udp.UDP): return
        data=ip.data.data
        if len(data)<20 or data[0]&192 or data[4:8]!=bytes.fromhex('2112a442'): return
        size=int.from_bytes(data[2:4],'big')
        if size%4 or size+20!=len(data): return
        return tuple(map(ipaddress.ip_address,(ip.src,ip.dst)))
    except (dpkt.UnpackError,ValueError,AttributeError,IndexError,TypeError): return

def devices():
    global lib
    ptr=c.c_void_p
    lib=c.CDLL(str(Path(os.environ['SystemRoot'])/'System32/Npcap/wpcap.dll'))
    lib.pcap_open_live.restype=ptr
    for name in ('pcap_close','pcap_freealldevs','pcap_datalink','pcap_next_ex','pcap_setnonblock'):
        getattr(lib,name).argtypes=[ptr]+[ptr]*({'pcap_next_ex':2}.get(name,0))
    lib.pcap_setnonblock.argtypes=[ptr,c.c_int,c.c_char_p]
    head=ptr()
    err=c.create_string_buffer(256)
    if lib.pcap_findalldevs(c.byref(head),err): raise RuntimeError(err.value)
    result={}
    try:
        p=head.value
        while p:
            p,name,desc=(ptr*3).from_address(p)
            result[f'{len(result)+1}   {c.string_at(desc or name).decode(errors="replace")}']=c.string_at(name)
    finally: lib.pcap_freealldevs(head)
    return result

def live(device,label):
    err=c.create_string_buffer(256)
    h=lib.pcap_open_live(device,65535,0,20,err)
    if not h: raise RuntimeError(err.value)
    try:
        if lib.pcap_setnonblock(h,1,err): raise RuntimeError(err.value)
        link=lib.pcap_datalink(h)
        if link not in (1,0,101,12,113,276,228,229): raise RuntimeError()
        events.put((label,))
        hdr,data=c.c_void_p(),c.c_void_p()
        while not stop.is_set():
            n=lib.pcap_next_ex(h,c.byref(hdr),c.byref(data))
            if n<0: raise RuntimeError('Capture interrupted. Check adapter.')
            if n==0: stop.wait(.008)
            else: yield c.string_at(data,c.c_uint.from_address(hdr.value+8).value),link
    finally: lib.pcap_close(h)


def scan():
    try:
        for name,device in automatic():
            if stop.is_set(): break
            try:
                for raw,link in live(device,name):
                    pair=decode(raw,link)
                    if pair:
                        events.put({ip for ip in pair if ip.is_global and not ip.is_multicast})
                break
            except (RuntimeError,OSError):
                continue
        else:
            raise RuntimeError('No usable adapter. Check Npcap and your connection.')
        events.put('Stopped')
    except Exception as exc: events.put(str(exc)[:78])

from PyQt6.QtCore import *
from PyQt6.QtGui import *
from PyQt6.QtWidgets import *
import time, math
from driver_setup import DriverSetup, installed
from streets import Streets,project,inverse

stop=threading.Event()
events=queue.Queue(10000)
mint='#78f6da'

def gradient(a,b,y,h):
    g=QLinearGradient(0,y,0,y+h)
    g.setColorAt(0,QColor(a))
    g.setColorAt(1,QColor(b))
    return g

def wrap(x):
    return (x+180)%360-180

def automatic():
    import uuid
    adapters=devices()
    api=c.windll.iphlpapi
    index=c.c_ulong()
    luid=c.c_ulonglong()
    guid=c.create_string_buffer(16)
    # Query the routing table locally, without contacting a remote host.
    if not (api.GetBestInterface(0x08080808,c.byref(index)) or
            api.ConvertInterfaceIndexToLuid(index,c.byref(luid)) or
            api.ConvertInterfaceLuidToGuid(c.byref(luid),guid)):
        key=str(uuid.UUID(bytes_le=guid.raw)).encode()
        for name,dev in adapters.items():
            if key in dev.lower(): yield name,dev
    for name,dev in adapters.items():
        if not any(k in name.lower() for k in ('loopback','wan miniport','bluetooth')):
            if 'key' not in locals() or key not in dev.lower(): yield name,dev

class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('STUN Map')
        self.setFixedSize(920,680)
        self.setStyleSheet("""
        QWidget {color:#effaff;font:14px 'Segoe UI'}
        QPushButton,QComboBox {border:1px solid rgba(205,245,255,68);border-radius:20px;
        background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #35546b,stop:1 #192f46);font-weight:600}
        QPushButton:hover,QComboBox:hover {background:#40627a;border-color:#7ae8dc}
        QPushButton:pressed {background:#122335}
        QPushButton#scan {background:qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #a8ffec,stop:1 #48ddc7);color:#072933}
        QPushButton#scan:hover {background:#cefff5}
        QComboBox {padding-left:17px;padding-right:8px}
        QComboBox QAbstractItemView {background:#172d43;selection-background-color:#326578}
        """)
        self.paths=[]
        for code,polys in world:
            path=QPainterPath()
            for poly in polys:
                path.addPolygon(QPolygonF([QPointF(x,-y) for x,y in poly]))
            self.paths.append((code,path))
        self.view=[0,-8,1]
        self.target=self.view.copy()
        self.drag=None
        self.drawer=0
        self.open=False
        self.running=False
        self.reset()
        self.layers=[]
        for lines in (borders,lakes):
            paths={}
            for line in lines:
                x,y=line[0]
                path=paths.setdefault((int(x//10),int(y//10)),QPainterPath())
                path.moveTo(x,-y)
                for u,v in line[1:]: path.lineTo(u,-v)
            self.layers.append([(p.boundingRect(),p) for p in paths.values()])
        self.start=self.button('Scan',758,25,130,self.toggle)
        self.start.setObjectName('scan')
        self.info=self.button('More info   +',738,561,126,self.details)
        self.button('+',820,126,42,lambda:self.zoom(1.5))
        self.button('−',820,176,42,lambda:self.zoom(1/1.5))
        self.button('◎',820,226,42,self.center).setToolTip('Recenter map')
        self.setup=DriverSetup(self)
        self.setup.progress.connect(self.setup_progress)
        self.setup.finished.connect(self.setup_finished)
        if not installed():
            self.city='First-time setup'
            self.status='Scan downloads and opens the official Npcap driver installer.'
        self.streets=Streets(self)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.frame)
        self.timer.start(16)

    def button(self,name,x,y,w,fn):
        b=QPushButton(name,self)
        b.setGeometry(x,y,w,42)
        b.clicked.connect(fn)
        if w==42: b.setStyleSheet('font-size:21px')
        return b

    def reset(self):
        self.counts=Counter()
        self.total=0
        self.leader=self.focus_area=self.point=self.code=None
        self.city='Ready to scan'
        self.region='—'
        self.status='Press Scan to use your active network'
        self.network='Automatic network'
        self.place=None
        self.lastMove=0
        self.manual=False
        self.reveal=1
        self.previous=self.city
        self.last_frame=time.monotonic()
        self.target=[0,-8,1]

    def toggle(self):
        if self.running:
            stop.set()
            self.start.setEnabled(False)
            return
        if not installed():
            self.start.setEnabled(False)
            self.start.setText('Setting up…')
            self.city='Setting up Npcap'
            self.setup.start()
            return
        self.begin_scan()

    def setup_progress(self,message):
        self.status=message

    def setup_finished(self,error):
        self.start.setEnabled(True)
        if error:
            self.start.setText('Retry')
            self.city='Npcap required'
            self.status=error
            return
        self.begin_scan()

    def begin_scan(self):
        self.timer.setInterval(16)
        self.reset()
        self.running=True
        self.city='Listening for STUN…'
        self.status='Waiting for a public address'

        self.start.setText('Stop')
        stop.clear()
        threading.Thread(target=scan,daemon=True).start()

    def receive(self):
        for _ in range(1000):
            try: item=events.get_nowait()
            except queue.Empty: break
            if isinstance(item,tuple):
                self.network=item[0].split("   ",1)[-1]
                continue
            if isinstance(item,str):
                self.running=False

                self.start.setEnabled(True)
                self.start.setText('Scan')
                if not self.counts: self.city='No public IP found'
                if item!='Stopped' or not self.counts: self.status=item
                break
            self.total+=1
            self.counts.update(item)
            if not self.counts: continue
            top=self.counts.most_common(2)
            ip,n=top[0]
            if len(top)>1 and top[1][1]==n:
                if self.leader and not self.manual: self.target=[0,-8,1]
                self.leader=self.focus_area=self.point=self.code=self.place=None
                self.region='—'
                self.city='No clear leader yet'
                self.status='Multiple IPs tied for first'
                continue
            if n==1:
                self.city='First packet • Waiting for a repeat'
                self.status=str(ip)
                continue
            if ip!=self.leader:
                self.leader=ip
                rec,prefix=db.get_with_prefix_len(str(ip))
                rec=rec or {}
                broad=prefix < (24 if ip.version==4 else 48)
                def name(obj): return obj.get('names',{}).get('en')
                region=name((rec.get('subdivisions') or [{}])[0])
                self.region=region or 'Unavailable'
                loc=rec.get('location',{})
                self.place=name(rec.get('city',{}))
                coarse=broad or (loc.get('accuracy_radius') or 0)>50
                city=f'{self.place} area' if self.place and coarse else self.place
                country=name(rec.get('country',{}))
                self.city=', '.join(dict.fromkeys(filter(None,[city,region,country]))) or 'No network location on record'
                self.code=rec.get('country',{}).get('iso_code')
                loc=rec.get('location',{})
                self.point=(loc['longitude'],-loc['latitude']) if self.place and 'longitude' in loc and 'latitude' in loc else None
                if self.point and (not -180<=self.point[0]<=180 or not -85<=self.point[1]<=85 or self.point==(0,0)):
                    self.point=None
                self.focus_area=self.point
                if coarse:
                    self.point=None
                if not self.manual: self.center()
            self.status=f'{ip}    ·    {n:,} packet{"s" if n!=1 else ""}'

    def details(self):
        self.timer.setInterval(16)
        self.open=not self.open
        self.info.setText('Less info   −' if self.open else 'More info   +')

    def center(self):
        self.manual=False
        self.target=[*self.focus_area,8 if self.point else 5] if self.focus_area else [0,-8,1]

    def zoom(self,factor):
        self.timer.setInterval(16)
        self.target[2]=min(82000,max(1,self.target[2]*factor))
        self.manual=True
        self.lastMove=time.monotonic()


    def wheelEvent(self,e):
        if 96<e.position().y()<510-self.drawer*124:
            steps=e.angleDelta().y()/120 or e.pixelDelta().y()/100
            factor=1.38**max(-4,min(4,steps))
            old=self.target[2]
            self.zoom(factor)
            if self.target[2]!=old:
                dx=e.position().x()-460
                dy=e.position().y()-(296-59*self.drawer)
                delta=(1/old-1/self.target[2])/2.22
                self.target[0]=wrap(self.target[0]+dx*delta)
                y=self.target[1]
                anchor=inverse(project(y)+dy/(old*2.22)) if old>32 else y+dy/(old*2.22)
                dy/=self.target[2]*2.22
                self.target[1]=inverse(project(anchor)-dy) if self.target[2]>32 else max(-85,min(85,anchor-dy))
                e.accept()

    def mousePressEvent(self,e):
        if self.view[2]>32 and QRectF(48,470-round(124*self.drawer),206,26).contains(e.position()):
            webbrowser.open('https://www.openstreetmap.org/copyright')
            return
        if 96<e.position().y()<510-self.drawer*124:
            self.manual=True
            self.drag=e.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self,e):
        if self.drag is not None:
            d=(self.drag-e.position())/(2.22*self.view[2])
            self.manual=True
            self.drag=e.position()
            self.view[0]=self.target[0]=wrap(self.view[0]+d.x())
            y=self.view[1]
            self.view[1]=self.target[1]=inverse(project(y)+d.y()) if self.view[2]>32 else max(-85,min(85,y+d.y()))
            self.lastMove=time.monotonic()

    def mouseReleaseEvent(self,e):
        self.drag=None
        self.unsetCursor()

    def frame(self):
        self.receive()
        now=time.monotonic()
        dt=min(.05,now-self.last_frame)
        self.last_frame=now
        if self.city!=self.previous:
            self.previous=self.city
            self.reveal=0
        self.reveal=min(1,self.reveal+dt*3.5)
        ease=1-math.exp(-15*dt)
        self.drawer+=(float(self.open)-self.drawer)*ease
        x,y,z=self.view
        tx,ty,tz=self.target
        # Interpolate inverse scale so the cursor anchor stays still.
        nz=1/((1-ease)/z+ease/tz)
        ny=inverse(project(y)+(project(ty)-project(y))*ease) if min(z,tz)>32 else y+(ty-y)*ease
        self.view=[wrap(x+wrap(tx-x)*ease),ny,nz]
        moving=abs(tz-nz)>.001*tz or (abs(wrap(tx-x))+abs(ty-y))*nz>.04
        if not moving: self.view=self.target.copy()
        active=moving or abs(self.open-self.drawer)>.001 or self.reveal<1 or self.drag is not None
        interval=16 if active or self.streets.pending else (33 if self.running or self.point or nz>32 else 120)
        if self.timer.interval()!=interval: self.timer.setInterval(interval)
        self.info.move(738,561-round(124*self.drawer))
        self.update()

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(),gradient('#102036','#070e1e',0,680))
        def glow(x,y,r,color):
            g=QRadialGradient(x,y,r)
            g.setColorAt(0,QColor(color))
            g.setColorAt(1,QColor(0,0,0,0))
            p.setBrush(g)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(x,y),r,r)
        def text(x,y,s,size=14,color='#a3bfd3',bold=False,width=650):
            f=QFont('Segoe UI')
            f.setPixelSize(size)
            f.setBold(bold)
            p.setFont(f)
            p.setPen(QColor(color))
            p.drawText(QPointF(x,y),p.fontMetrics().elidedText(str(s),Qt.TextElideMode.ElideRight,width))
        def panel(x,y,w,h,a,b):
            glass=gradient(a,b,y,h)
            glass.setColorAt(.015,QColor('#694e92a9'))
            glass.setColorAt(.21,QColor(a))
            p.setBrush(glass)
            p.setPen(QPen(QColor('#82ceecff'),1))
            p.drawRoundedRect(QRectF(x,y,w,h),26,26)
        glow(120,80,380,'#663390a4')
        glow(840,590,430,'#66374c99')
        phase=time.monotonic()%2/2
        if self.running:
            k=phase*2 if phase<.5 else 2-2*phase
            glow(120+660*k,85,135,'#4931d5ca')
            p.setPen(QPen(QColor(mint),2))
            p.drawLine(int(96+660*k),85,int(144+660*k),85)
        def dot(x,y,active):
            p.setBrush(Qt.BrushStyle.NoBrush)
            if active:
                p.setPen(QPen(QColor(110,255,220,int(200*(1-phase))),2))
                p.drawEllipse(QPointF(x,y),7+phase*16,7+phase*16)
            p.setBrush(QColor(mint))
            p.setPen(QPen(QColor('#cafff7'),1.5))
            p.drawEllipse(QPointF(x,y),5,5)
        text(274,52,self.network,14,mint,False,450)
        dot(51,46,self.running)
        text(73,54,'STUN Map',24,'white',True)
        panel(32,92,856,535,'#132f43','#091527')
        p.save()
        clip=QPainterPath()
        clip.addRoundedRect(QRectF(33,93,854,533),25,25)
        p.setClipPath(clip)
        glow(380,230,420,'#45296483')
        x,y,z=self.view
        cy=296-59*self.drawer
        scale=2.22*z
        online=z>32.001
        if online:
            settled=self.target[2]>32 and time.monotonic()-self.lastMove>.22 and abs(z-self.target[2])<self.target[2]*.02 and self.drag is None
            detail=self.streets.draw(p,x,y,scale,cy,505-round(124*self.drawer),settled)
        else:
            p.save()
            p.translate(460,cy)
            p.scale(scale,scale)
            # Repeat only the worlds intersecting the viewport.
            for offset in (-360,0,360):
                if abs(offset-x)>180+428/scale: continue
                p.save()
                p.translate(offset-x,-y)
                p.setPen(QPen(QColor('#1958c8e0'),0))
                for i in range(-180,181,15): p.drawLine(i,-90,i,90)
                for i in range(-90,91,15): p.drawLine(-180,i,180,i)
                p.setPen(QPen(QColor('#142f44'),0))
                for code,path in self.paths:
                    p.setBrush(QColor('#419c99' if code==self.code else '#34576c'))
                    p.drawPath(path)
                visible=QRectF(x-offset-430/scale,y-240/scale,860/scale,580/scale)
                for layer,paths in enumerate(self.layers):
                    if not layer and z<2: continue
                    p.setPen(QPen(QColor('#829aafba' if not layer else '#17374b'),0))
                    p.setBrush(Qt.BrushStyle.NoBrush if not layer else QColor('#123048'))
                    for bounds,path in paths:
                        if visible.intersects(bounds): p.drawPath(path)
                p.restore()
            p.restore()
            occupied=[QRectF(32,90,145,58),QRectF(803,100,80,182)]
            def label(name,px,py,selected=False):
                if not (42<px<875 and 112<py<490-self.drawer*124): return
                font=QFont("Segoe UI")
                font.setPixelSize(13)
                font.setBold(selected)
                width=QFontMetrics(font).horizontalAdvance(name)+20
                left=px+8 if px+width<875 else px-width
                box=QRectF(left,py-12,width,24)
                if not selected and any(box.intersects(r) for r in occupied): return
                occupied.append(box.adjusted(-10,-4,10,4))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor('#ca0c2031'))
                p.drawRoundedRect(box,8,8)
                p.setBrush(QColor(mint if selected else '#ccddec'))
                p.drawEllipse(QPointF(px,py),2,2)
                text(left+8,py+5,name,13,mint if selected else '#e4f1ff',selected)
            if self.point:
                label(self.place,460+wrap(self.point[0]-x)*scale,cy+(self.point[1]-y)*scale,True)
            for pop,name,u,v in cities:
                if pop<8500000/z**2: break
                if (not self.point or name!=self.place) and abs(v+y)*scale<240:
                    label(name,460+wrap(u-x)*scale,cy+(-v-y)*scale)
            for offset in (-360,0,360) if self.point else ():
                px=460+(self.point[0]+offset-x)*scale
                if not -45<px<965: continue
                py=cy+(self.point[1]-y)*scale
                glow(px,py,45,'#ad2ae2b7')
                dot(px,py,True)
        p.restore()
        if online:
            p.fillRect(48,108,378,32,QColor('#ed102036'))
            text(56,129,detail,13,mint,True)
            p.fillRect(48,top_y:=470-round(124*self.drawer),206,26,QColor('#ed102036'))
            text(56,top_y+18,'© OpenStreetMap contributors',12,'white',True)
        else:
            text(58,133,'LIVE   /   STUN' if self.running else 'UDP   /   STUN',12,mint,True)
        top=505-round(124*self.drawer)
        panel(32,top,856,128+round(124*self.drawer),'#db28435d','#f20e192e')
        text(58,top+29,'NETWORK ESTIMATE   /   MOST FREQUENT PUBLIC IP',11,mint,True)
        p.save()
        p.setOpacity(1-(1-self.reveal)**3)
        p.translate(0,10*(1-self.reveal)**3)
        text(58,top+68,self.city,27,'white',True,650)
        text(58,top+99,self.status,16,'#c6deea',False,650)
        p.restore()
        p.save()
        p.setClipRect(40,top+116,838,510-top)
        p.setPen(QColor('#405e7486'))
        p.drawLine(58,top+119,860,top+119)
        for i,(title,value) in enumerate([('State / region',self.region),('STUN packets',self.total),('Public IPs',len(self.counts)),('Leader share',f'{self.counts[self.leader]/self.total:.1%}' if self.leader else '—')]):
            xx=58+i*205
            text(xx,top+149,title,13)
            text(xx,top+178,value,18,'white',True,195)
        text(58,top+220,'IP results may show a provider or relay. Street detail does not improve IP accuracy.',14,'#b3d2df',False,800)
        p.restore()
        text(43,661,'Scroll to zoom   ·   Drag to pan   ·   Online streets above 32×',12)
        text(565,661,'Estimated city   ·   DB-IP City Lite   /   Natural Earth',12)
        p.end()

    def closeEvent(self,e):
        stop.set()
        e.accept()

if __name__=='__main__':
    if getattr(sys,'frozen',False):
        plugins=Path(sys._MEIPASS)/'PyQt6'/'Qt6'/'plugins'
        os.environ['QT_PLUGIN_PATH']=str(plugins)
        os.environ['QT_QPA_PLATFORM_PLUGIN_PATH']=str(plugins/'platforms')
        os.environ['QT_QPA_PLATFORM']='windows'
    app=QApplication(sys.argv)
    w=Window()
    from updates import Updates, VERSION
    w.setWindowTitle("STUN Map • "+VERSION)
    w.show()
    if getattr(sys,"frozen",False):
        w.updates=Updates(w)
    sys.exit(app.exec())
