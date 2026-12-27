#!/usr/bin/env python3
"""週次定例の数字をまとめて出す（2026-12-27 事業部長）。読むだけ。何も書き換えない。

使い方：python3 .claude/skills/weekly-meeting/scripts/weekly_numbers.py [--today 2026-12-27]
読むもの：
  departments/analytics/daily/<最新>.md と csv/<最新>_video_daily.csv・_traffic.csv（Analytics API・Data API）
  departments/analytics/studio/<最新>_content_28d/表データ.csv（Studioの書き出し：表示回数・クリック率）
  departments/analytics/studio/longs_ctr.csv（毎朝の48・96時間の記録）
出すもの：①メーター ②1日あたりの推移（直近と前の週）③新しい長尺の表示 ④検算と鮮度の警告。マークダウンで標準出力へ。
"""
import csv, re, sys, glob, os, datetime as dt, collections, statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../../..'))
DAILY = os.path.join(ROOT, 'departments/analytics/daily')
STUDIO = os.path.join(ROOT, 'departments/analytics/studio')
GOAL_DATE = dt.date(2027, 1, 31)
GOAL_SUBS, GOAL_HOURS = 1000, 4000
# 週ごとの目標（KGI・KPIダッシュボードと同じ。登録者, 長尺の再生時間）
MILESTONES = [(dt.date(2026,12,26),372,1612),(dt.date(2027,1,2),494,2074),(dt.date(2027,1,9),617,2536),
              (dt.date(2027,1,16),739,2998),(dt.date(2027,1,23),862,3460),(dt.date(2027,1,31),1000,4000)]

def latest(pattern):
    f = sorted(glob.glob(pattern))
    return f[-1] if f else None

def main():
    today = dt.date.today()
    if '--today' in sys.argv:
        today = dt.date.fromisoformat(sys.argv[sys.argv.index('--today')+1])
    warn = []
    md = latest(os.path.join(DAILY, '20*.md'))
    vd = latest(os.path.join(DAILY, 'csv', '*_video_daily.csv'))
    tr = latest(os.path.join(DAILY, 'csv', '*_traffic.csv'))
    if not (md and vd and tr):
        print('毎朝の数字が見つかりません'); sys.exit(2)
    text = open(md, encoding='utf-8').read()
    m = re.search(r'登録者 ([\d,]+)人', text); subs = int(m.group(1).replace(',', '')) if m else None
    m = re.search(r'確定している最終日 (\d{4}-\d{2}-\d{2})', text); api_last = dt.date.fromisoformat(m.group(1)) if m else None
    m = re.search(r'4,000時間（長尺だけ）：([\d.]+)時間', text); hours = float(m.group(1)) if m else None
    md_date = dt.date.fromisoformat(os.path.basename(md)[:10])
    if (today - md_date).days > 1: warn.append(f'毎朝の数字が{(today-md_date).days}日前（{md_date}）のまま。毎朝のタスクを確かめる')
    if api_last and (today - api_last).days > 4: warn.append(f'APIの確定日が{api_last}で古い')

    # 日別
    D = collections.defaultdict(lambda: collections.Counter())
    for x in csv.DictReader(open(vd, encoding='utf-8-sig')):
        d = D[x['day']]; t = 's' if x['type'] == 'ショート' else 'l'
        d[t+'v'] += int(x['views']); d[t+'h'] += float(x['estimatedMinutesWatched'])/60
        d[t+'sub'] += int(x['subscribersGained']) - int(x['subscribersLost'])
    for x in csv.DictReader(open(tr, encoding='utf-8-sig')):
        if x['type'] != 'ショート' and x['insightTrafficSourceType'] == 'RELATED_VIDEO':
            D[x['day']]['lrel'] += float(x['estimatedMinutesWatched'])/60
    days = sorted(D)
    last = dt.date.fromisoformat(days[-1])
    def avg(a, b, k):
        ks = [d for d in days if a <= dt.date.fromisoformat(d) <= b]
        return (sum(D[d][k] for d in ks)/len(ks), len(ks)) if ks else (0, 0)
    w1 = (last - dt.timedelta(days=6), last); w0 = (last - dt.timedelta(days=13), last - dt.timedelta(days=7))

    # ① メーター
    print(f'## ① 収益化メーター（{today}）\n')
    ms = next((x for x in MILESTONES if x[0] >= today - dt.timedelta(days=1)), MILESTONES[-1])
    left = (GOAL_DATE - today).days
    sub_pace = avg(*w1, 'ssub')[0] + avg(*w1, 'lsub')[0]
    hour_pace = avg(*w1, 'lh')[0]
    print('| | 今 | 目標（%s） | 1/31までに必要 | 直近7日のペース | このペースでの1/31 |' % ms[0])
    print('|---|---|---|---|---|---|')
    if subs is not None:
        need = (GOAL_SUBS - subs) / max(left, 1)
        print(f'| 登録者 | {subs}人 | {ms[1]}人（{subs-ms[1]:+d}） | 1日{need:.1f}人 | 1日{sub_pace:.1f}人（API確定分の純増） | 約{subs + sub_pace*left:.0f}人 |')
    if hours is not None:
        left_h = (GOAL_DATE - api_last).days if api_last else left
        need = (GOAL_HOURS - hours) / max(left_h, 1)
        print(f'| 長尺の再生時間 | {hours:.1f}時間（{api_last}確定） | {ms[2]}時間（{hours-ms[2]:+.0f}） | 1日{need:.1f}時間 | 1日{hour_pace:.1f}時間 | 約{hours + hour_pace*left_h:.0f}時間 |')
    print('\n出典：%s、%s\n' % (os.path.relpath(md, ROOT), os.path.relpath(vd, ROOT)))

    # ② 推移
    print(f'## ② 1日あたりの推移（API確定分。直近7日＝{w1[0]}〜{w1[1]}、前の7日＝{w0[0]}〜{w0[1]}）\n')
    print('| | 前の7日 | 直近7日 | 変化 |\n|---|---|---|---|')
    for k, name, unit in [('sv','ショートの再生','回'),('ssub','ショートからの登録（純増）','人'),('lv','長尺の再生','回'),
                          ('lh','長尺の再生時間','時間'),('lrel','　うち関連動画から','時間'),('lsub','長尺からの登録（純増）','人')]:
        a, b = avg(*w0, k)[0], avg(*w1, k)[0]
        ch = f'{(b/a-1)*100:+.0f}%' if a else '—'
        print(f'| {name} | {a:.1f}{unit} | {b:.1f}{unit} | {ch} |')
    print('\n日別（直近14日）：\n\n| 日 | ショート再生 | ショート登録 | 長尺再生 | 長尺時間 | 関連動画から |\n|---|---|---|---|---|---|')
    for d in days[-14:]:
        x = D[d]; print(f"| {d[5:]} | {x['sv']} | {x['ssub']} | {x['lv']} | {x['lh']:.0f} | {x['lrel']:.0f} |")

    # ③ 新しい長尺の表示（Studioの書き出し）
    st = latest(os.path.join(STUDIO, '20*_content_28d'))
    print('\n## ③ 長尺の表示回数とクリック率（Studioの書き出し）\n')
    if st:
        sd = dt.date.fromisoformat(os.path.basename(st)[:10])
        if (today - sd).days > 7:
            warn.append(f'Studioの書き出しが{(today-sd).days}日前（{sd}）。定例の最初に取り直す（社則3章0）')
        rows = list(csv.DictReader(open(os.path.join(st, '表データ.csv'), encoding='utf-8-sig')))[1:]
        keys = list(rows[0].keys()); imp, ctr = keys[-2], keys[-1]
        def pd(s):
            try: return dt.datetime.strptime(s, '%b %d, %Y').date()
            except Exception: return None
        L = [r for r in rows if r['長さ'].isdigit() and int(r['長さ']) > 180 and pd(r['動画公開時刻'])]
        L.sort(key=lambda r: pd(r['動画公開時刻']))
        print(f'書き出し：{os.path.relpath(st, ROOT)}（28日分の合計。公開が新しい回ほど日数が短い）\n')
        print('| 公開 | 動画 | 表示回数 | クリック率 | 再生 | 再生時間 | 平均視聴割合 |\n|---|---|---|---|---|---|---|')
        for r in L[-14:]:
            print(f"| {pd(r['動画公開時刻']).strftime('%m/%d')} | {r['動画のタイトル'][:24]} | {r[imp]} | {r[ctr]}% | {r['視聴回数']} | {float(r['総再生時間（単位: 時間）']):.0f}h | {r['平均視聴割合 (%)']}% |")
    else:
        warn.append('Studioの書き出しが見つからない')

    # ④ 検算と警告
    print('\n## ④ 検算と鮮度\n')
    tot_sub = sum(D[d]['ssub'] + D[d]['lsub'] for d in days)
    print(f'- APIの日別の登録の純増（{days[0]}〜{days[-1]}の合計）：{tot_sub}人。Data APIの登録者数 {subs}人 と大きく食い違わないかを目で確かめる。')
    print(f'- APIの最終確定日：{api_last}（それより後の日は数字に入っていない）。')
    for w in warn: print(f'- ⚠ {w}')
    if not warn: print('- 警告なし')

if __name__ == '__main__':
    main()
