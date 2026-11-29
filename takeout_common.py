"""
사진 관리 도우미 - 공통 모듈 (takeout_common.py)

메뉴(takeout_manager.py)와 엔진(dupe_engine.py, json_engine.py)이 함께 쓰는 코드입니다.
* 설정값(사진 폴더·순서·환경설정) 받기, 폴더 스캔, 진행 상태, 작업 기록(로그), 파일 이동/복사/삭제 기록
* 엔진용 작은 HTTP 서버 틀(run_engine)
이 파일은 직접 실행하지 않습니다. 실제 코드는 parts/common/ 폴더의 파일들에 나뉘어 있고, 이 파일이 불러옵니다.
"""
import argparse
import csv
import hashlib
import io
import json
import mimetypes
import os
import re
import shutil
import string
import sys
import threading
import time
import uuid
from collections import defaultdict
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

try:
    from PIL import Image, ImageOps
except ImportError:
    Image = None
    ImageOps = None


def _load_parts(group):
    """parts/{group} 폴더의 파일을 번호 순서대로, 이 파일과 '같은 공간'에서 실행합니다.
    (ROOT·OPTS 같은 공용 값을 서로 바꿔 쓰기 때문에 한 덩어리처럼 동작해야 합니다)"""
    d = Path(__file__).resolve().parent / "parts" / group
    for f in sorted(d.glob("*.py")):
        exec(compile(f.read_text(encoding="utf-8"), str(f), "exec"), globals())


_load_parts("common")


__all__ = [n for n in dir() if not n.startswith("__") and n not in ("ROOT", "ORDER", "_load_parts")]
