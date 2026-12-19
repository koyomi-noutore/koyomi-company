"""python3 -m unittest discover -s scripts/tests"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.setdefault("KOYOMI_EPISODE_DIR", os.path.join(os.path.dirname(__file__), "../../outputs/2026-11-26_w10_005"))   # 読み込み時に要るだけ（中身は使わない）
import ep_check as C


def same(a, b):
    """2つの label の物が同じと数えられるか（repeat_problems・index_problems と同じ見方）。"""
    A, B = C._objects_of(a), C._objects_of(b)
    return bool(A & B) or any(C._same_obj(x, y) for x in A for y in B)


class SameObj(unittest.TestCase):
    def test_one_kanji_after_modifier(self):
        # 2026-12-19 監査 xlong_ny 再審査2 の見落とし
        self.assertTrue(same("白い布が青", "踏み台の布が青"))
        self.assertTrue(same("赤い実が大きい", "植木の実が大きい"))
        self.assertTrue(same("小さな箱がない", "箱がない"))
        self.assertTrue(same("舞う葉が増える", "葉が1枚緑"))

    def test_object_of_keeps_kanji(self):
        self.assertEqual(C._object_of("植木の実が大きい"), "実")
        self.assertEqual(C._object_of("踏み台の布が青"), "布")

    def test_one_kanji_compound_is_other(self):
        for a, b in [("干し柿", "柿"), ("すり鉢", "鉢"), ("手押し車", "車"), ("ごみ箱", "箱"),
                     ("花火", "火"), ("網戸", "戸"), ("呼び鈴", "鈴"), ("めん棒", "棒")]:
            self.assertFalse(C._same_obj(a, b), (a, b))

    def test_short_hiragana_guard(self):
        self.assertFalse(C._same_obj("まり", "かたまり"))
        self.assertFalse(C._same_obj("うさぎ", "雪うさぎ"))
        self.assertFalse(C._same_obj("い", "白い"))

    def test_existing_matches(self):
        self.assertTrue(C._same_obj("植木", "植木鉢"))
        self.assertTrue(C._same_obj("干し柿", "柿") is False)


if __name__ == "__main__":
    unittest.main()
