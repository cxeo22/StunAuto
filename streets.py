"""On-demand map browsing only. No endpoint data enters this module."""
import math
import time
from collections import OrderedDict
from PyQt6.QtCore import Qt,QRectF,QStandardPaths,QUrl
from PyQt6.QtGui import QImage,QColor
from PyQt6.QtNetwork import QNetworkAccessManager,QNetworkDiskCache,QNetworkRequest
from updates import VERSION

def project(y):
    return math.degrees(math.asinh(math.tan(math.radians(max(-85.05,min(85.05,y))))))

def inverse(y):
    return math.degrees(math.atan(math.sinh(math.radians(max(-180,min(180,y))))))

def visible(x,y,scale,cy,bottom):
    level=max(1,min(18,round(math.log2(scale*360/256))))
    count=2**level
    size=360*scale/count
    u=(180+x)*scale
    v=(180+project(y))*scale
    for a in range(math.floor((u-427)/size),math.ceil((u+427)/size)):
        for b in range(max(0,math.floor((v+93-cy)/size)),min(count,math.ceil((v+bottom-cy)/size))):
            yield (level,a%count,b),QRectF(460+a*size-u,cy+b*size-v,size+.6,size+.6)

class Streets:
    def __init__(self,parent):
        self.net=QNetworkAccessManager(parent)
        cache=QNetworkDiskCache(self.net)
        cache.setCacheDirectory(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.CacheLocation)+'/tiles')
        cache.setMaximumCacheSize(160*1024*1024)
        self.net.setCache(cache)
        self.images=OrderedDict()
        self.pending=set()
        self.arrival={}
        self.errors={}
        self.delay=0

    def request(self,key):
        z,x,y=key
        req=QNetworkRequest(QUrl(f'https://tile.openstreetmap.org/{z}/{x}/{y}.png'))
        req.setRawHeader(b'User-Agent',f'StunAuto/{VERSION} (+https://github.com/cxeo22/StunAuto)'.encode())
        req.setTransferTimeout(12000)
        self.pending.add(key)
        reply=self.net.get(req)
        def finish():
            self.pending.discard(key)
            img=QImage.fromData(reply.readAll(),'PNG')
            if img.isNull():
                self.errors[key]=time.monotonic()+90
                if reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute) in (403,429):
                    self.delay=time.monotonic()+600
            else:
                self.images[key]=img
                self.arrival[key]=time.monotonic()
                if len(self.images)>96:
                    old,_=self.images.popitem(last=False)
                    self.arrival.pop(old,None)
            reply.deleteLater()
        reply.finished.connect(finish)

    def draw(self,p,x,y,scale,cy,bottom,settled):
        p.save()
        p.setClipRect(QRectF(33,93,854,bottom-93),Qt.ClipOperation.IntersectClip)
        p.fillRect(QRectF(33,93,854,bottom-93),QColor('#173044'))
        missing=failed=False
        now=time.monotonic()
        for key,rect in visible(x,y,scale,cy,bottom):
            if key in self.images:
                self.images.move_to_end(key)
                p.setOpacity(min(1,(now-self.arrival[key])*5))
                p.drawImage(rect,self.images[key])
                p.setOpacity(1)
            elif max(self.delay,self.errors.get(key,0))>now:
                failed=True
            else:
                missing=True
                # Keep cached lower-resolution streets visible during a zoom.
                z,u,v=key
                for step in range(1,5):
                    parent=(z-step,u>>step,v>>step)
                    if parent in self.images:
                        side=256/(1<<step)
                        p.drawImage(rect,self.images[parent],QRectF((u%(1<<step))*side,(v%(1<<step))*side,side,side))
                        break
                if settled and key not in self.pending and len(self.pending)<3:
                    self.request(key)
        p.restore()
        return 'Street map unavailable • Zoom out for offline map' if failed else ('Loading streets…' if missing else 'Street map • No IP pins')
