"""2026-12-22 CEO指摘：クリスマス30問（2026-12-24_xlong_xmaseve）第2問のケーキ・第6問のサラダのボウルの大きさの違いが
スマホで見分けられない。左の絵（a）の物を切り出し、長さ1.44倍に拡大して右の絵（b）に貼る（Vertex は使わない）。
何度実行しても同じ結果（元の b は使わず、a から作り直す。ほかの違いの範囲は今の b を残す）。
  python3 scripts/custom/xmas1224_size_fix.py
"""
import json
from pathlib import Path
import cv2
import numpy as np

EP = Path(__file__).resolve().parents[2] / "outputs" / "2026-12-24_xlong_xmaseve"
SCALE = 1.44


def poly(shape, pts, off, zoom):
    m = np.zeros(shape[:2], np.uint8)
    p = np.array([[x / zoom + off[0], y / zoom + off[1]] for x, y in pts], np.int32)
    cv2.fillPoly(m, [p], 255)
    return m


def cut(img, rough, grow=6, shrink=9):
    """手書きの輪郭を GrabCut で線に合わせる。"""
    k = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * n + 1, 2 * n + 1))
    gc = np.full(rough.shape, cv2.GC_BGD, np.uint8)
    gc[cv2.dilate(rough, k(grow)) > 0] = cv2.GC_PR_BGD
    gc[rough > 0] = cv2.GC_PR_FGD
    gc[cv2.erode(rough, k(shrink)) > 0] = cv2.GC_FGD
    cv2.setRNGSeed(1)
    cv2.grabCut(img, gc, None, np.zeros((1, 65)), np.zeros((1, 65)), 5, cv2.GC_INIT_WITH_MASK)
    m = np.where((gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_CLOSE, k(2))


def blend(dst, src, mask):
    a = (cv2.GaussianBlur(mask, (5, 5), 1.0).astype(np.float32) / 255)[..., None]
    return (src * a + dst * (1 - a)).round().astype(np.uint8)


# 輪郭は確認用の拡大図の座標（off＝左上、zoom＝倍率）
Q = {
    2: dict(off=(300, 950), zoom=2,
            obj=[(462, 760), (475, 705), (520, 650), (590, 620), (720, 597), (870, 588), (990, 622), (1080, 668), (1118, 715), (1137, 765),
                 (1140, 880), (1136, 950), (1100, 980), (970, 1028), (850, 1047), (720, 1043), (600, 1022), (510, 978), (468, 925), (460, 850)],
            erase=[(622, 540), (775, 553), (850, 600), (920, 690), (908, 742), (820, 738), (745, 712), (675, 668), (610, 600)],
            edge=[(628, 618), (680, 603), (730, 597), (800, 591), (872, 588)],
            front=[[(340, 100), (520, 110), (600, 300), (650, 490), (700, 535), (790, 592), (898, 682), (893, 712), (840, 718), (775, 695),
                    (700, 640), (650, 590), (625, 535), (560, 535), (480, 505), (410, 440), (370, 320)],
                   [(1400, 500), (1545, 540), (1440, 640), (1420, 770), (1385, 890), (1325, 955), (1262, 978), (1248, 910), (1278, 815),
                    (1238, 835), (1205, 878), (1170, 868), (1175, 835), (1228, 745), (1300, 665), (1385, 560)]],
            anchor=(801, 1046), label="ケーキが大きい"),
    6: dict(off=(0, 600), zoom=3,
            obj=[(303, 700), (312, 662), (345, 632), (395, 602), (425, 590), (432, 548), (500, 565), (550, 522), (610, 500), (665, 500),
                 (705, 522), (760, 508), (815, 528), (860, 515), (885, 485), (950, 475), (1005, 456), (1050, 470), (1095, 512), (1120, 535),
                 (1175, 532), (1215, 560), (1228, 592), (1275, 612), (1280, 660), (1260, 720), (1240, 800), (1225, 890), (1190, 955),
                 (1115, 1012), (1040, 1048), (930, 1070), (800, 1076), (670, 1064), (560, 1040), (475, 998), (415, 945), (365, 875),
                 (328, 800), (305, 740)],
            erase=None,
            front=[[(1500, 440), (1680, 380), (1680, 1500), (1445, 1500), (1360, 1200), (1300, 1080), (1228, 930), (1220, 850), (1235, 790),
                    (1245, 715), (1300, 640), (1390, 550)],
                   [(215, 750), (245, 748), (245, 790), (300, 810), (325, 860), (322, 920), (312, 940), (330, 960), (348, 1210), (335, 1260),
                    (260, 1275), (175, 1262), (165, 1245), (150, 940), (115, 925), (112, 860), (130, 820), (195, 790), (200, 755)],
                   [(235, 1365), (260, 1340), (640, 1170), (940, 1048), (1010, 1050), (1330, 1095), (1345, 1130), (1500, 1500), (600, 1500), (250, 1405)]],
            anchor=(790, 1072), label="サラダのボウルが大きい"),
}


def main():
    ans = json.loads((EP / "answers.json").read_text(encoding="utf-8"))
    qs = {x["q"]: x for x in ans["questions"]}
    for q, c in Q.items():
        a = cv2.imread(str(EP / f"q{q}_a.png"))
        b = cv2.imread(str(EP / f"q{q}_b.png"))
        A = next(x for x in qs[q]["answers"] if x["label"] == c["label"])
        x0, y0, x1, y1 = A.get("old_box_px") or A["box_px"]
        b[y0:y1, x0:x1] = a[y0:y1, x0:x1]                     # 前の小さい描き直しを消して左の絵に戻す
        rough = poly(a.shape, c["obj"], c["off"], c["zoom"])
        obj = cut(a, rough) & cv2.dilate(rough, np.ones((7, 7), np.uint8))
        obj = cv2.dilate(obj, np.ones((5, 5), np.uint8))       # 黒い輪郭線を落とさない
        src = a
        if c["erase"]:                                        # 物の上に重なる道具は、拡大する前に消す
            er = poly(a.shape, c["erase"], c["off"], c["zoom"]) & cv2.dilate(rough, np.ones((5, 5), np.uint8))
            ring = (cv2.dilate(er, np.ones((31, 31), np.uint8)) > 0) & (er == 0) & (rough > 0) & (a.min(axis=2) > 205)
            tmp = a.copy()                                          # 物の外の色を引き込まないように、外は白いクリームの色にしてから埋める
            tmp[cv2.erode(rough, np.ones((5, 5), np.uint8)) == 0] = np.median(a[ring], axis=0)
            src = blend(a, cv2.inpaint(tmp, er, 9, cv2.INPAINT_TELEA), er)
            edge = np.array([[x / c["zoom"] + c["off"][0], y / c["zoom"] + c["off"][1]] for x, y in c["edge"]], np.int32)
            top = np.zeros(obj.shape, np.uint8)
            cv2.fillPoly(top, [np.vstack([edge, edge[::-1] - [0, 40]])], 255)
            obj[top > 0] = 0                                        # ふちより上に残る道具の切れ端は使わない
            cv2.polylines(src, [edge], False, (60, 75, 95), 2, cv2.LINE_AA)
            obj = np.maximum(obj, cv2.dilate(cv2.polylines(np.zeros_like(obj), [edge], False, 255, 2), np.ones((3, 3), np.uint8)))   # 道具に隠れていた上のふちの線
        ax = c["anchor"][0] / c["zoom"] + c["off"][0]
        ay = c["anchor"][1] / c["zoom"] + c["off"][1]
        M = np.float32([[SCALE, 0, ax * (1 - SCALE)], [0, SCALE, ay * (1 - SCALE)]])
        size = (a.shape[1], a.shape[0])
        big = cv2.warpAffine(src, M, size, flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
        bm = cv2.warpAffine(obj, M, size, flags=cv2.INTER_LINEAR)
        new = blend(b, big, bm)
        front = np.zeros(obj.shape, np.uint8)
        for f in c["front"]:                                  # 手前にある物（手・こしょうひき・トレー・頭）は上に戻す
            front = np.maximum(front, cut(a, poly(a.shape, f, c["off"], c["zoom"]), 5, 7))
        front[cv2.dilate(bm, np.ones((15, 15), np.uint8)) == 0] = 0
        new = blend(new, a, front)
        cv2.imwrite(str(EP / f"q{q}_b.png"), new)
        # 長さの比（実測）と答えの範囲
        def box(m):
            ys, xs = np.where(m > 127)
            return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        o, n = box(obj), box(bm)
        r = ((n[2] - n[0]) / (o[2] - o[0]), (n[3] - n[1]) / (o[3] - o[1]))
        diff = (np.abs(new.astype(int) - a.astype(int)).max(axis=2) > 15).astype(np.uint8)
        near = diff & (cv2.dilate(bm, np.ones((25, 25), np.uint8)) > 0)
        ys, xs = np.where(near)
        nb = [int(min(n[0], xs.min())), int(min(n[1], ys.min())), int(max(n[2], xs.max() + 1)), int(max(n[3], ys.max() + 1))]
        A.setdefault("old_box_px", [x0, y0, x1, y1])
        A["box_px"] = nb
        k = ans["questions"][0]["scale_to_screen"]
        A["box_screen"] = [round(v * k) for v in nb]
        circ = [A["box_screen"][0] + 4, A["box_screen"][1] + 4, A["box_screen"][2] - 4, A["box_screen"][3] - 4]
        A["circle_a_screen"] = A["circle_b_screen"] = circ
        A["object_w_px"] = int(n[2] - n[0])
        A["object_picture_width_pct"] = round((n[2] - n[0]) / a.shape[1] * 100, 2)
        A["object_screen_width_pct"] = round((n[2] - n[0]) * k / 1920 * 100, 2)
        A["size_ratio"] = [round(float(r[0]), 3), round(float(r[1]), 3)]
        A["made_by"] = "program"
        A["note"] = f"2026-12-22 CEO指摘で、左の絵の物をプログラムで長さ{SCALE}倍に拡大（Vertex不使用）"
        print(q, c["label"], "長さの比", A["size_ratio"], "box", nb, "screen", A["box_screen"])
    (EP / "answers.json").write_text(json.dumps(ans, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
