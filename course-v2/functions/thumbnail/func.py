"""无数据库副作用的封面函数；原图与处理结果持久化归图书服务。"""
import io
from PIL import Image, ImageOps
from fdk import response

Image.MAX_IMAGE_PIXELS = 20_000_000

def handler(ctx, data=None):
    raw = data.getvalue() if data else b''
    if not raw or len(raw) > 5 * 1024 * 1024:
        return response.Response(ctx, response_data='invalid image size', status_code=400)
    try:
        with Image.open(io.BytesIO(raw)) as source:
            image = ImageOps.exif_transpose(source)
            image.thumbnail((320, 320))
            image = image.convert('RGBA' if 'A' in image.getbands() else 'RGB')
            output = io.BytesIO()
            image.save(output, format='PNG')
            return response.Response(ctx, response_data=output.getvalue(), headers={'Content-Type': 'image/png'})
    except (OSError, ValueError, Image.DecompressionBombError):
        return response.Response(ctx, response_data='invalid image', status_code=400)
