"""Gemini 画像モデルの小さなラッパー。**Vertex への HTTP は scripts/vertex_meter.py だけが出す**（社則7-2、2026-12-21）。
ここは絵を作る呼び出し（generate・generate_batch）だけ。許可リスト・月の上限・金額の記録は vertex_meter が行う。
文字・音声のモデルを呼ぶ関数と AI Studio は消した。
記録先は logs/vertex_usage.jsonl（回の名前は KOYOMI_IMAGE_USAGE_LOG の置き場所のフォルダ名、または KOYOMI_RUN）。"""
import base64, io, json, os, sys, time
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import vertex_meter

DEFAULT_MODEL = "gemini-3-pro-image"


def _request(prompt, images, aspect, size, fmt="PNG"):
    parts = [{"text": prompt}]
    for im in images:
        buf = io.BytesIO()
        if fmt == "JPEG":
            im.convert("RGB").save(buf, "JPEG", quality=95)
        else:
            im.convert("RGB").save(buf, "PNG")
        parts.append({"inline_data": {"mime_type": f"image/{fmt.lower()}",
                                      "data": base64.b64encode(buf.getvalue()).decode()}})
    return {"contents": [{"parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE"],
                                 "imageConfig": {"aspectRatio": aspect, "imageSize": size}}}


def _image_of(res):
    for p in res["candidates"][0]["content"]["parts"]:
        d = p.get("inlineData") or p.get("inline_data")
        if d:
            return Image.open(io.BytesIO(base64.b64decode(d["data"]))).convert("RGB")
    raise RuntimeError("画像が返りませんでした: " + json.dumps(res)[:500])


def generate(prompt, images=(), model=DEFAULT_MODEL, aspect="16:9", size="2K"):
    """絵を1枚作る（許可リスト・月の上限・記録は vertex_meter.generate_content が行う）。"""
    res = vertex_meter.generate_content(model, _request(prompt, images, aspect, size), size=size)
    return _image_of(res)


def generate_batch(jobs, model=DEFAULT_MODEL, poll=30, max_wait=6 * 3600, name="koyomi"):
    """複数枚を同時4件ずつ Vertex で1枚ずつ作る。jobs = {key: {"prompt", "images", "aspect", "size"}}。
    戻り値は {key: Image}（失敗した key は入らない）。上限・許可リストで止まったら、その場で止める（SystemExit）。"""
    vertex_meter.check(os.environ.get("KOYOMI_CHANNEL", "koyomi"), n=len(jobs))   # 全部の見積りが残りを超えるなら、1枚も作らない
    from concurrent.futures import ThreadPoolExecutor

    def one(kj):
        k, j = kj
        for attempt in range(6):      # 429（1分あたりの上限）のときは待ってやり直す（2026-12-16）
            try:
                return str(k), generate(j["prompt"], j.get("images", ()), model, j.get("aspect", "16:9"), j.get("size", "2K"))
            except SystemExit:
                raise
            except Exception as e:
                if "429" in str(e) and attempt < 5:
                    time.sleep(25 * (attempt + 1))
                    continue
                print(f"[gemini] Vertex の {k} は失敗：{str(e)[:200]}", flush=True)
                return str(k), None
    with ThreadPoolExecutor(int(os.environ.get("KOYOMI_IMAGE_WORKERS", "4"))) as ex:
        return {k: im for k, im in ex.map(one, jobs.items()) if im is not None}
