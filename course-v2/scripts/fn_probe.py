"""无额外依赖的真实函数探测，用于部署后确认候选镜像能够冷启动处理图片。"""
import struct
import urllib.request
import zlib


def chunk(kind,data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)


def probe(function_id):
    width,height=640,480
    pixels=(b'\0'+b'\x27\x5d\x50'*width)*height
    image=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b'')
    request=urllib.request.Request('http://127.0.0.1:18081/invoke/'+function_id,data=image,headers={'Content-Type':'image/png'})
    with urllib.request.urlopen(request,timeout=45) as response:result=response.read()
    assert result.startswith(b'\x89PNG\r\n\x1a\n') and struct.unpack('>II',result[16:24])==(320,240),'Candidate function returned invalid thumbnail'
    return dict(status='PASSED',size=[320,240],bytes=len(result))
