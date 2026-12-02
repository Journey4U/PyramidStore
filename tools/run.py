# coding=utf-8
# 本地测试：用 MuseTV 同款基类（base/spider.py）+ 桩模块（tools/com）跑一遍爬虫的完整流程。
# 用法（仓库根目录）：
#   python tools/run.py plugin/py_cctv.py
#   python tools/run.py plugin/py_maccms_web.py '{"host":"https://www.voflix.com"}' 繁花
# 依赖：pip install requests lxml pyquery pycryptodome
# 说明：getCache/setCache/getProxyUrl/browserFetch 依赖壳，这里只能走兜底分支；最终以真机为准。
import os
import sys
import json
import time
import traceback
from importlib.machinery import SourceFileLoader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, ROOT)


def show(label, fn):
    t = time.time()
    try:
        r = fn()
        n = ''
        if isinstance(r, dict):
            n = len(r.get('class') or r.get('list') or [])
        print(f'[{label}] OK n={n} {time.time() - t:.1f}s')
        return r
    except Exception:
        print(f'[{label}] ERR {time.time() - t:.1f}s')
        traceback.print_exc(limit=3)
        return None


def main():
    if len(sys.argv) < 2:
        print(__doc__ or 'usage: python tools/run.py <spider.py> [ext] [keyword]')
        return
    path = sys.argv[1]
    ext = sys.argv[2] if len(sys.argv) > 2 else ''
    key = sys.argv[3] if len(sys.argv) > 3 else '纪录片'
    name = os.path.basename(path)[:-3]
    sp = SourceFileLoader(name, path).load_module().Spider()
    show('init', lambda: sp.init(ext) or {})
    print('name:', sp.getName())
    home = show('home', lambda: sp.homeContent(True)) or {}
    for c in (home.get('class') or [])[:8]:
        print('   ', c['type_id'], c['type_name'])
    show('homeVideo', lambda: sp.homeVideoContent())
    vod_id = None
    if home.get('class'):
        tid = home['class'][0]['type_id']
        cate = show(f'category {tid}', lambda: sp.categoryContent(tid, '1', False, {})) or {}
        for v in (cate.get('list') or [])[:3]:
            print('   ', v.get('vod_name'), '|', v.get('vod_remarks'), '|', v.get('vod_id'))
        print('    page/pagecount:', cate.get('page'), cate.get('pagecount'))
        if cate.get('list'):
            vod_id = cate['list'][0]['vod_id']
    srch = show(f'search {key}', lambda: sp.searchContent(key, False, '1')) or {}
    for v in (srch.get('list') or [])[:3]:
        print('   ', v.get('vod_name'), '|', v.get('vod_id'))
    if not vod_id and srch.get('list'):
        vod_id = srch['list'][0]['vod_id']
    if not vod_id:
        return
    det = show('detail', lambda: sp.detailContent([vod_id])) or {}
    vod = (det.get('list') or [{}])[0]
    print('    from:', (vod.get('vod_play_from') or '')[:80])
    print('    url :', (vod.get('vod_play_url') or '')[:160])
    if not vod.get('vod_play_url'):
        return
    flag = (vod.get('vod_play_from') or '').split('$$$')[0]
    ep = vod['vod_play_url'].split('$$$')[0].split('#')[0].split('$')[-1]
    play = show('player', lambda: sp.playerContent(flag, ep, [])) or {}
    print('   ', json.dumps(play, ensure_ascii=False)[:300])


if __name__ == '__main__':
    main()
