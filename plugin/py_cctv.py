# coding=utf-8
# 央视栏目（CCTV 点播）—— MuseTV / FongMi 现行 py 写法
# 2026-12 由 py_cctv.py + py_cctv_full.py 合并重写：
#   - 「栏目大全」= 原 py_cctv_full（频道/分类/字母筛选，年份/月份看往期）
#   - 精选栏目 = 原 py_cctv 的固定栏目（ext 里可以自定义）
#   - 搜索：栏目名本地匹配（央视接口没有关键词搜索，栏目表缓存 1 小时）
#   - 播放：直取 m3u8，多档画质（超清/高清/标清/流畅），只列真实存在的档位
# 配置：
# {"key":"py_cctv","name":"央视栏目","type":3,"api":"https://raw.githubusercontent.com/Journey4U/PyramidStore/main/plugin/py_cctv.py",
#  "searchable":1,"quickSearch":1,"filterable":1,
#  "ext":{"columns":{"探索发现":"TOPC1451557893544236"}}}      # ext 可省略
import sys
import json
import time

sys.path.append('..')
from base.spider import Spider


class Spider(Spider):
    UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
    API = 'https://api.cntv.cn'
    # 精选栏目：TOPC 开头是栏目 id，VIDA 开头是专辑 id（2026-12 沙箱实测都有数据）
    COLUMNS = {
        '探索发现': 'TOPC1451557893544236',
        '动物世界': 'TOPC1451378967257534',
        '创新进行时': 'TOPC1570875218228998',
        '我爱发明': 'TOPC1569314345479107',
        '经典咏流传': 'VIDAIiNbDQzOjE5mLl3T4t2B220403',
    }
    QUALITY = [('超清', '2000'), ('高清', '1200'), ('标清', '850'), ('流畅', '450')]
    _col_cache = {'t': 0, 'docs': []}   # 类属性：栏目表缓存，跨实例共享

    def getName(self):
        return '央视栏目'

    def init(self, extend=''):
        cfg = {}
        try:
            cfg = json.loads(extend) if isinstance(extend, str) and extend.strip().startswith('{') else (extend if isinstance(extend, dict) else {})
        except Exception:
            cfg = {}
        cols = cfg.get('columns')
        self.columns = cols if isinstance(cols, dict) and cols else dict(self.COLUMNS)
        self.header = {'User-Agent': self.UA, 'Origin': 'https://tv.cctv.com', 'Referer': 'https://tv.cctv.com/'}

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def destroy(self):
        pass

    # ---------------- 工具 ----------------
    def _json(self, url, timeout=8):
        try:
            return self.fetch(url, headers=self.header, timeout=timeout).json()
        except Exception as e:
            self.log(f'cctv fetch fail {url}: {e}')
            return {}

    @staticmethod
    def _years():
        now = int(time.strftime('%Y'))
        return [{'n': '全部', 'v': ''}] + [{'n': str(y), 'v': str(y)} for y in range(now, 1999, -1)]

    def _filters(self):
        months = [{'n': '全部', 'v': ''}] + [{'n': '%02d' % m, 'v': '%02d' % m} for m in range(12, 0, -1)]
        f = {'ALL': self.FULL_FILTER + [{'key': 'year', 'name': '年份', 'value': self._years()},
                                        {'key': 'month', 'name': '月份', 'value': months}]}
        for tid in self.columns.values():
            if tid.startswith('TOPC'):
                f[tid] = [{'key': 'year', 'name': '年份', 'value': self._years()}]
        return f

    # ---------------- 首页 ----------------
    def homeContent(self, filter):
        classes = [{'type_id': 'ALL', 'type_name': '栏目大全'}]
        classes += [{'type_id': v, 'type_name': k} for k, v in self.columns.items()]
        return {'class': classes, 'filters': self._filters()}

    def homeVideoContent(self):
        return {'list': []}   # 首页不联网，避免壳的首页限时

    # ---------------- 分类 ----------------
    def _column_docs(self, extend, pg, n=20):
        q = {'fl': extend.get('fl', ''), 'fc': extend.get('fc', ''), 'cid': extend.get('cid', ''), 'p': pg}
        qs = '&'.join(f'{k}={v}' for k, v in q.items())
        jo = self._json(f'{self.API}/lanmu/columnSearch?{qs}&n={n}&serviceId=tvcctv&t=json')
        rsp = jo.get('response') or {}
        return rsp.get('docs') or [], int(rsp.get('numFound') or 0)

    def _col_item(self, doc, date=''):
        last = ((doc.get('lastVIDE') or {}).get('videoSharedCode')) or '_'
        name, logo = doc.get('column_name', ''), doc.get('column_logo', '')
        return {'vod_id': '|'.join(['col', last, date, name, logo]), 'vod_name': name, 'vod_pic': logo,
                'vod_remarks': ((doc.get('lastVIDE') or {}).get('videoTitle') or '').replace(f'《{name}》', '').strip()[:20]}

    def categoryContent(self, tid, pg, filter, extend):
        extend = extend or {}
        pg = str(pg or '1')
        if tid == 'ALL':
            year, month = extend.get('year', ''), extend.get('month', '')
            date = (year + month) if year else ''
            docs, total = self._column_docs(extend, pg)
            vods = [self._col_item(d, date) for d in docs]
            pc = max(1, (total + 19) // 20) if total else (int(pg) + 1 if vods else int(pg))
            return {'list': vods, 'page': int(pg), 'pagecount': pc, 'limit': 20, 'total': total}
        d = extend.get('year', '')
        path = 'getVideoListByColumn' if tid.startswith('TOPC') else 'getVideoListByAlbumIdNew'
        jo = self._json(f'{self.API}/NewVideo/{path}?id={tid}&d={d}&p={pg}&n=20&sort=desc&mode=0&serviceId=tvcctv&t=json')
        data = jo.get('data') or {}
        vods = []
        for v in data.get('list') or []:
            vods.append({'vod_id': '|'.join(['vid', v.get('guid', ''), v.get('title', ''), v.get('image', '')]),
                         'vod_name': v.get('title', ''), 'vod_pic': v.get('image', ''),
                         'vod_remarks': v.get('time', '')[:10] if v.get('time') else ''})
        total = int(data.get('total') or 0)
        pc = max(1, (total + 19) // 20) if total else int(pg)
        return {'list': vods, 'page': int(pg), 'pagecount': pc, 'limit': 20, 'total': total}

    # ---------------- 详情 ----------------
    def detailContent(self, ids):
        p = ids[0].split('|')
        if p[0] == 'vid':
            guid, title, img = p[1], p[2], p[3] if len(p) > 3 else ''
            vod = {'vod_id': ids[0], 'vod_name': title, 'vod_pic': img, 'vod_play_from': 'CCTV',
                   'vod_play_url': f'{title}${guid}'}
            return {'list': [vod]}
        _, last, date, name, logo = (p + ['', '', '', '', ''])[:5]
        if last == '_':
            return {'list': [{'vod_id': ids[0], 'vod_name': name, 'vod_pic': logo,
                              'vod_content': '该栏目暂无可播节目', 'vod_play_from': 'CCTV', 'vod_play_url': '暂无$_'}]}
        info = self._json(f'{self.API}/video/videoinfoByGuid?guid={last}&serviceId=tvcctv')
        ctid = info.get('ctid', '')
        jo = self._json(f'{self.API}/NewVideo/getVideoListByColumn?id={ctid}&d={date}&p=1&n=100&sort=desc&mode=0&serviceId=tvcctv&t=json')
        eps = [f"{v.get('title', '').replace('#', ' ').replace('$', ' ')}${v.get('guid', '')}"
               for v in (jo.get('data') or {}).get('list') or []]
        if not eps:
            eps = [f'最新一期${last}']
        vod = {'vod_id': ids[0], 'vod_name': (date + ' ' if date else '') + name, 'vod_pic': logo,
               'type_name': info.get('channel', ''), 'vod_year': date[:4],
               'vod_content': '默认只列最新 100 期；往期在「栏目大全」里选年份/月份再进入。',
               'vod_play_from': 'CCTV', 'vod_play_url': '#'.join(eps)}
        return {'list': [vod]}

    # ---------------- 搜索（栏目名本地匹配） ----------------
    def searchContent(self, key, quick, pg='1'):
        if str(pg) != '1':
            return {'list': [], 'page': int(pg), 'pagecount': 1}
        c = type(self)._col_cache
        if not c['docs'] or time.time() - c['t'] > 3600:
            docs, _ = self._column_docs({}, '1', n=500)
            if docs:
                c['docs'], c['t'] = docs, time.time()
        vods = [self._col_item(d) for d in c['docs'] if key and key in d.get('column_name', '')]
        return {'list': vods, 'page': 1, 'pagecount': 1}

    # ---------------- 播放 ----------------
    def playerContent(self, flag, id, vipFlags):
        jo = self._json(f'https://vdn.apps.cntv.cn/api/getHttpVideoInfo.do?pid={id}')
        master = (jo.get('hls_url') or '').strip()
        if not master:
            return {'parse': 0, 'url': '', 'header': self.header}
        # 子清单路径：/asp/hls/<档位>/.../<档位>.m3u8，逐档探测，最多花 6 秒
        urls, deadline = [], time.time() + 6
        base = master.split('?')[0]
        if '/asp/hls/main/' in base:
            for name, q in self.QUALITY:
                if time.time() > deadline:
                    break
                u = base.replace('/asp/hls/main/', f'/asp/hls/{q}/').rsplit('/', 1)[0] + f'/{q}.m3u8'
                try:
                    r = self.fetch(u, headers=self.header, timeout=min(3, max(1, deadline - time.time())))
                    if r.status_code == 200 and '#EXTM3U' in r.text[:20]:
                        urls += [name, u]
                except Exception:
                    pass
        urls += ['自适应', master]
        return {'parse': 0, 'url': urls if len(urls) > 2 else master, 'header': self.header}

    def localProxy(self, param):
        return [404, 'text/plain', '']

    FULL_FILTER = [
        {'key': 'cid', 'name': '频道', 'value': [{'n': '全部', 'v': ''}] + [{'n': n, 'v': v} for n, v in [
            ('CCTV-1综合', 'EPGC1386744804340101'), ('CCTV-2财经', 'EPGC1386744804340102'),
            ('CCTV-3综艺', 'EPGC1386744804340103'), ('CCTV-4中文国际', 'EPGC1386744804340104'),
            ('CCTV-5体育', 'EPGC1386744804340107'), ('CCTV-6电影', 'EPGC1386744804340108'),
            ('CCTV-7国防军事', 'EPGC1386744804340109'), ('CCTV-8电视剧', 'EPGC1386744804340110'),
            ('CCTV-9纪录', 'EPGC1386744804340112'), ('CCTV-10科教', 'EPGC1386744804340113'),
            ('CCTV-11戏曲', 'EPGC1386744804340114'), ('CCTV-12社会与法', 'EPGC1386744804340115'),
            ('CCTV-13新闻', 'EPGC1386744804340116'), ('CCTV-14少儿', 'EPGC1386744804340117'),
            ('CCTV-15音乐', 'EPGC1386744804340118'), ('CCTV-16奥林匹克', 'EPGC1634630207058998'),
            ('CCTV-17农业农村', 'EPGC1563932742616872'), ('CCTV-5+体育赛事', 'EPGC1468294755566101')]]},
        {'key': 'fc', 'name': '分类', 'value': [{'n': '全部', 'v': ''}] + [{'n': x, 'v': x} for x in
            '新闻 体育 综艺 健康 生活 科教 经济 农业 法治 军事 少儿 动画 纪实 戏曲 音乐 影视'.split()]},
        {'key': 'fl', 'name': '字母', 'value': [{'n': '全部', 'v': ''}] + [{'n': chr(c), 'v': chr(c)} for c in range(65, 91)]},
    ]
