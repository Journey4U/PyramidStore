# coding=utf-8
# 哔哩哔哩 —— MuseTV / FongMi 现行 py 写法
# 2026-12 由 py_bilibili.py（关键词视频）+ py_bilivd.py（关键词视频带 cookie）+ py_bilimd.py（番剧/影视）合并重写：
#   - 接口换成现行 wbi 签名（搜索、播放），游客 buvid3/buvid4 自动从 /x/frontend/finger/spi 取
#   - 分类：热门、排行榜、番剧、国创、电影、电视剧、纪录片、综艺 + ext 里自定义的关键词分类
#   - 播放：普通视频走 html5 mp4（durl，parse:0 直链 + Referer）；番剧/影视走 pgc 播放接口，
#     会员片、地区限制片拿不到地址时退回嗅探 B 站播放页
#   - 登录 cookie（可选，画质更高、可看会员内容）放 ext.cookie，不再写死在源码里
# 配置：
# {"key":"py_bilibili","name":"哔哩哔哩","type":3,"api":"https://raw.githubusercontent.com/Journey4U/PyramidStore/main/plugin/py_bilibili.py",
#  "searchable":1,"quickSearch":1,"filterable":0,
#  "ext":{"cookie":"SESSDATA=xxx; bili_jct=xxx","tags":["纪录片","演唱会","4K"]}}       # ext 整段可省略
import re
import sys
import json
import time
import hashlib
from urllib.parse import urlencode

sys.path.append('..')
from base.spider import Spider


class Spider(Spider):
    UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
    API = 'https://api.bilibili.com'
    MIXIN = [46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39,
             12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63,
             57, 62, 11, 36, 20, 34, 44, 52]
    # pgc 分类：season_type
    PGC = [('pgc_1', '番剧'), ('pgc_4', '国创'), ('pgc_2', '电影'), ('pgc_5', '电视剧'), ('pgc_3', '纪录片'), ('pgc_7', '综艺')]
    TAGS = ['纪录片', '演唱会', '4K', '美食', '科普']
    _wbi = {'key': '', 't': 0}        # 类属性：wbi 密钥缓存（官方每天换，缓存 1 小时）
    _guest = {}                         # 类属性：游客 buvid

    def getName(self):
        return '哔哩哔哩'

    def init(self, extend=''):
        cfg = {}
        try:
            cfg = json.loads(extend) if isinstance(extend, str) and extend.strip().startswith('{') else (extend if isinstance(extend, dict) else {})
        except Exception:
            cfg = {}
        self.user_cookie = self._parse_cookie(cfg.get('cookie') or '')
        tags = cfg.get('tags')
        self.tags = [str(t) for t in tags] if isinstance(tags, list) and tags else list(self.TAGS)
        self.header = {'User-Agent': self.UA, 'Referer': 'https://www.bilibili.com/', 'Origin': 'https://www.bilibili.com'}

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def destroy(self):
        pass

    # ---------------- cookie / wbi ----------------
    @staticmethod
    def _parse_cookie(s):
        ck = {}
        for part in s.split(';'):
            if '=' in part:
                k, v = part.strip().split('=', 1)
                ck[k.strip()] = v.strip()
        return ck

    def _cookies(self):
        ck = dict(type(self)._guest)
        if not ck:
            try:
                d = self.fetch(self.API + '/x/frontend/finger/spi', headers=self.header, timeout=6).json().get('data') or {}
                ck = {'buvid3': d.get('b_3', ''), 'buvid4': d.get('b_4', '')}
                type(self)._guest.update(ck)
            except Exception:
                ck = {}
        ck.update(self.user_cookie)
        return ck

    def _mixin_key(self):
        c = type(self)._wbi
        if c['key'] and time.time() - c['t'] < 3600:
            return c['key']
        try:
            img = self.fetch(self.API + '/x/web-interface/nav', headers=self.header, cookies=self._cookies(),
                             timeout=6).json()['data']['wbi_img']
            raw = img['img_url'].rsplit('/', 1)[1].split('.')[0] + img['sub_url'].rsplit('/', 1)[1].split('.')[0]
            c['key'], c['t'] = ''.join(raw[i] for i in self.MIXIN)[:32], time.time()
        except Exception as e:
            self.log(f'bili wbi key fail: {e}')
        return c['key']

    def _sign(self, params):
        p = dict(params)
        key = self._mixin_key()
        if not key:
            return p
        p['wts'] = int(time.time())
        p = {k: re.sub(r"[!'()*]", '', str(v)) for k, v in sorted(p.items())}
        p['w_rid'] = hashlib.md5((urlencode(p) + key).encode()).hexdigest()
        return p

    def _get(self, path, params=None, wbi=False, timeout=8):
        try:
            r = self.fetch(self.API + path, params=self._sign(params or {}) if wbi else params,
                           headers=self.header, cookies=self._cookies(), timeout=timeout)
            return r.json()
        except Exception as e:
            self.log(f'bili get fail {path}: {e}')
            return {}

    # ---------------- 列表项 ----------------
    @staticmethod
    def _clean(s):
        return re.sub(r'<[^>]+>', '', s or '').replace('&quot;', '"').replace('&amp;', '&').strip()

    @staticmethod
    def _pic(u):
        u = u or ''
        return ('https:' + u) if u.startswith('//') else u

    @staticmethod
    def _dur(d):
        if isinstance(d, int):
            return '%d:%02d' % (d // 60, d % 60)
        return str(d or '')

    def _ugc(self, v):
        return {'vod_id': f"av_{v.get('aid') or v.get('id')}", 'vod_name': self._clean(v.get('title')),
                'vod_pic': self._pic(v.get('pic')), 'vod_remarks': self._dur(v.get('duration'))}

    # ---------------- 首页 / 分类 ----------------
    def homeContent(self, filter):
        classes = [{'type_id': 'hot', 'type_name': '热门'}, {'type_id': 'rank', 'type_name': '排行榜'}]
        classes += [{'type_id': k, 'type_name': n} for k, n in self.PGC]
        classes += [{'type_id': 'tag_' + t, 'type_name': t} for t in self.tags]
        return {'class': classes}

    def homeVideoContent(self):
        return {'list': []}   # 首页不联网，避免壳的首页限时

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        vods, pagecount = [], pg
        if tid == 'hot':
            d = self._get('/x/web-interface/popular', {'pn': pg, 'ps': 20}).get('data') or {}
            vods = [self._ugc(v) for v in d.get('list') or []]
            pagecount = pg + 1 if not d.get('no_more') and vods else pg
        elif tid == 'rank':
            if pg == 1:
                d = self._get('/x/web-interface/ranking/v2', {'rid': 0, 'type': 'all'}).get('data') or {}
                vods = [self._ugc(v) for v in d.get('list') or []]
            pagecount = 1
        elif tid.startswith('pgc_'):
            st = tid[4:]
            d = self._get('/pgc/season/index/result', {'order': 2, 'season_status': -1, 'style_id': -1, 'sort': 0,
                                                       'area': -1, 'pagesize': 20, 'type': 1, 'st': st,
                                                       'season_type': st, 'page': pg}).get('data') or {}
            for v in d.get('list') or []:
                vods.append({'vod_id': f"ss_{v.get('season_id')}", 'vod_name': v.get('title', ''),
                             'vod_pic': self._pic(v.get('cover')), 'vod_remarks': v.get('index_show') or v.get('badge') or ''})
            pagecount = pg + 1 if d.get('has_next') else pg
        elif tid.startswith('tag_'):
            return self._search(tid[4:], pg)
        return {'list': vods, 'page': pg, 'pagecount': pagecount, 'limit': 20, 'total': 999 if pagecount > pg else len(vods)}

    # ---------------- 搜索 ----------------
    def _search(self, key, pg, stype='video'):
        d = self._get('/x/web-interface/wbi/search/type', {'search_type': stype, 'keyword': key, 'page': pg}, wbi=True).get('data') or {}
        vods = []
        for v in d.get('result') or []:
            if stype == 'video':
                vods.append(self._ugc(v))
            elif v.get('season_id'):
                vods.append({'vod_id': f"ss_{v['season_id']}", 'vod_name': self._clean(v.get('title')),
                             'vod_pic': self._pic(v.get('cover')), 'vod_remarks': v.get('season_type_name', '')})
        pages = int(d.get('numPages') or pg)
        return {'list': vods, 'page': pg, 'pagecount': max(pg, pages), 'limit': 20, 'total': int(d.get('numResults') or len(vods))}

    def searchContent(self, key, quick, pg='1'):
        pg = int(pg or 1)
        res = self._search(key, pg)
        if pg == 1 and not quick:
            # 第一页把番剧/影视结果放前面
            extra = []
            for st in ('media_bangumi', 'media_ft'):
                extra += self._search(key, 1, st)['list']
            res['list'] = extra + res['list']
        return res

    # ---------------- 详情 ----------------
    def detailContent(self, ids):
        vid = ids[0]
        if vid.startswith('ss_'):
            r = (self._get('/pgc/view/web/season', {'season_id': vid[3:]}).get('result')) or {}
            eps = []
            for e in r.get('episodes') or []:
                name = (e.get('show_title') or e.get('long_title') or e.get('title') or '').replace('#', ' ').replace('$', ' ')
                eps.append(f"{name}$ep_{e.get('id')}_{e.get('cid')}")
            vod = {'vod_id': vid, 'vod_name': r.get('title', ''), 'vod_pic': self._pic(r.get('cover')),
                   'type_name': '/'.join(x if isinstance(x, str) else x.get('name', '') for x in r.get('styles') or []),
                   'vod_year': (r.get('publish') or {}).get('pub_time', '')[:4],
                   'vod_area': ','.join(a.get('name', '') for a in r.get('areas') or []),
                   'vod_remarks': (r.get('new_ep') or {}).get('desc', ''),
                   'vod_actor': (r.get('actors') or '').replace('\n', ' '),
                   'vod_content': r.get('evaluate', ''),
                   'vod_play_from': 'B站', 'vod_play_url': '#'.join(eps)}
            return {'list': [vod]}
        aid = vid[3:] if vid.startswith('av_') else vid
        v = self._get('/x/web-interface/view', {'aid': aid}).get('data') or {}
        if not v:
            return {'list': []}
        pages = v.get('pages') or []
        eps = [f"{(p.get('part') or '第%d P' % (i + 1)).replace('#', ' ').replace('$', ' ')}$av_{aid}_{p.get('cid')}"
               for i, p in enumerate(pages)]
        vod = {'vod_id': vid, 'vod_name': v.get('title', ''), 'vod_pic': self._pic(v.get('pic')),
               'type_name': v.get('tname', ''), 'vod_year': time.strftime('%Y', time.localtime(v.get('pubdate') or 0)),
               'vod_remarks': self._dur(v.get('duration')), 'vod_director': (v.get('owner') or {}).get('name', ''),
               'vod_content': v.get('desc', ''), 'vod_play_from': 'B站', 'vod_play_url': '#'.join(eps)}
        return {'list': [vod]}

    # ---------------- 播放 ----------------
    def playerContent(self, flag, id, vipFlags):
        head = {'User-Agent': self.UA, 'Referer': 'https://www.bilibili.com/'}
        kind, a, cid = (id.split('_') + ['', '', ''])[:3]
        if kind == 'av':
            d = self._get('/x/player/wbi/playurl', {'avid': a, 'cid': cid, 'qn': 80, 'fnval': 1, 'fnver': 0,
                                                    'fourk': 1, 'platform': 'html5', 'high_quality': 1}, wbi=True).get('data') or {}
            durl = d.get('durl') or []
            if durl:
                return {'parse': 0, 'url': durl[0]['url'], 'header': head}
            return {'parse': 1, 'url': f'https://www.bilibili.com/video/av{a}', 'header': head}
        if kind == 'ep':
            jo = self._get('/pgc/player/web/playurl', {'ep_id': a, 'cid': cid, 'qn': 80, 'fnval': 1, 'fnver': 0, 'fourk': 1})
            durl = (jo.get('result') or {}).get('durl') or []
            if durl:
                return {'parse': 0, 'url': durl[0]['url'], 'header': head}
            # 会员片 / 地区限制：交给嗅探播放页
            return {'parse': 1, 'url': f'https://www.bilibili.com/bangumi/play/ep{a}', 'header': head}
        return {'parse': 0, 'url': '', 'header': head}

    def localProxy(self, param):
        return [404, 'text/plain', '']
