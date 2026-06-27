"""
utils/validators.py
資料驗證工具。

用途：
1. 檢查 URL 格式
2. 檢查上傳圖片副檔名
"""

import re

from config import ALLOWED_IMAGE_EXTENSIONS


def is_valid_url(url):
    """
    檢查 URL 是否為 http:// 或 https:// 開頭。
    """
    if not url:
        return False

    pattern = r"^https?://[^\s/$.?#].[^\s]*$"
    return re.match(pattern, url) is not None


def allowed_image_file(filename):
    """
    檢查圖片副檔名是否允許。
    """
    if "." not in filename:
        return False

    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_IMAGE_EXTENSIONS
