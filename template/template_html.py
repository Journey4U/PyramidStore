# coding=utf-8
# ============================================================================
# MuseTV / FongMi 现行 py 源模板 —— HTML 网页站通用版（stui / MacCMS 网页皮为例）
# 汇总了知识库里各源反复用到的写法：多域名测活 + 缓存、pyquery 解析、folder 二级目录、
# 搜索多页并发、图片/m3u8 本地代理（新返回格式）、Cloudflare 盾用 browserFetch 兜底。
#
# 配置（api 必须是 .py 地址，ext 传 JSON 给 init）：
# {"key":"py_html","name":"网页站模板","type":3,"api":"https://raw.githubusercontent.com/Journey4U/PyramidStore/main/template/template_html.py",
#  "searchable":1,"quickSearch":1,"filterable":1,
#  "ext":{"hosts":["https://a.example","https://b.example"],"proxy":0}}
#
# 换站时一般只改：CLASSES、各 SEL_* 选择器、URL 模板（CATE_URL/SEARCH_URL）、_play_url()。
# ============================================================================
import re
import sys
import json
import time
import base64
from urllib.parse import quote, urljoin
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from pyquery import PyQuery as pq

sys.path.append('..')
from base.spider import Spider


class Spider(Spider):
    UA = 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36'
    HOSTS = []                  # 默认候选域名；ext.hosts 会覆盖
    CACHE_KEY = 'py_html_host'  # 壳的本地缓存 key（跨重启保留测活结果）
    CACHE_TTL = 1800

    # ---- 站点结构（stui 模板为例）----
    CLASSES = [('1', '电影'), ('2', '电视剧')]          # (type_id, 名称)；type_id 以 folder: 开头表示二级目录
    CATE_URL = '{host}/vodtype/{tid}-{pg}.html'
    SEARCH_URL = '{host}/vodsearch/{wd}----------{pg}---.html'
    SEL_ITEM = '.stui-vodlist li'
    SEL_LINK = 'a.stui-vodlist__thumb'
    SEL_TITLE = 'h4 a'
    SEL_PIC_ATTR = 'data-original'
    SEL_REMARK = '.pic-text'
    ALIVE_MARK = 'stui-vodlist'                 # 测活时页面里必须出现的字样（防止停放页/广告页冒充）
    SEARCH_PAGES = 3                            # 搜索并发页数

    def getName(self):
        return 'HTML 站模板'

    # ================= 初始化与域名 =================
    def init(self, extend=''):
        try:
            cfg = json.loads(extend) if extend and extend.strip().startswith('{') else {}
        except Exception:
            cfg = {}
        hosts = cfg.get('hosts') or ([extend] if extend and extend.startswith('http') else []) or self.HOSTS
        self.hosts = [h.rstrip('/') for h in hosts]
        self.use_proxy = str(cfg.get('proxy', '0')) == '1'
        self.headers = {'User-Agent': self.UA, 'Accept-Language': 'zh-CN,zh;q=0.9'}
        self.host = self._pick_host()
        if self.host:
            self.headers['Referer'] = self.host + '/'

    def _pick_host(self):
        # 1) 壳缓存（MuseTV 的 getCache 走本地 127.0.0.1 服务；脱离壳时会异常，直接忽略）
        try:
            c = self.getCache(self.CACHE_KEY)
            if isinstance(c, dict) and c.get('host') in self.hosts:
                return c['host']
        except Exception:
            pass
        if not self.hosts:
            return ''

        # 2) 并发测活，按候选顺序取第一个可用
        def ok(h):
            try:
                r = requests.get(h + '/', headers=self.headers, timeout=6, verify=False)
                return r.status_code == 200 and self.ALIVE_MARK in r.text
            except Exception:
                return False

        alive = []
        with ThreadPoolExecutor(max_workers=min(8, len(self.hosts))) as ex:
            futs = {ex.submit(ok, h): h for h in self.hosts}
            for f in as_completed(futs):
                if f.result():
                    alive.append(futs[f])
        host = sorted(alive, key=self.hosts.index)[0] if alive else self.hosts[0]
        try:
            self.setCache(self.CACHE_KEY, {'host': host, 'expiresAt': int(time.time()) + self.CACHE_TTL})
        except Exception:
            pass
        return host

    # ================= 请求 =================
    def _get(self, url):
        """普通请求；遇到 Cloudflare 挑战时交给 MuseTV 的 browserFetch（旧壳会返回 state=error，照原路走）"""
        try:
            r = requests.get(url, headers=self.headers, timeout=10, verify=False)
            r.encoding = 'utf-8'
            text = r.text
            if self.shieldState(text, r.status_code, r.headers.get('server', ''), r.headers.get('cf-mitigated', '')) == 1:
                b = self.browserFetch(url, headers=self.headers)
                if b.get('state') == 'ok':
                    return b.get('text', '')
            return text
        except Exception:
            return ''

    # ================= 解析 =================
    def _abs(self, u):
        return urljoin(self.host + '/', u) if u else ''

    def _pic(self, u):
        u = self._abs(u)
        if u and self.use_proxy:
            return self.getProxyUrl() + '&type=img&url=' + quote(base64.b64encode(u.encode()).decode())
        return u

    def _list(self, html):
        out = []
        if not html:
            return out
        doc = pq(html)
        for li in doc(self.SEL_ITEM).items():
            a = li(self.SEL_LINK)
            href = a.attr('href') or li('a').attr('href')
            if not href or (href.startswith('http') and not href.startswith(self.host)):   # 站外链接多半是广告
                continue
            out.append({'vod_id': href,
                        'vod_name': a.attr('title') or li(self.SEL_TITLE).text(),
                        'vod_pic': self._pic(a.attr(self.SEL_PIC_ATTR) or li('img').attr('src')),
                        'vod_remarks': li(self.SEL_REMARK).text()})
        return out

    # ================= 接口 =================
    def homeContent(self, filter):
        return {'class': [{'type_id': t, 'type_name': n} for t, n in self.CLASSES], 'filters': {}}

    def homeVideoContent(self):
        return {'list': self._list(self._get(self.host + '/'))[:30]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = str(pg or '1')
        if tid.startswith('folder:'):
            # 二级目录示例：点进 folder 条目后，tid 就是条目的 vod_id
            url = self._abs(tid[len('folder:'):])
        else:
            url = self.CATE_URL.format(host=self.host, tid=tid, pg=pg)
        vods = self._list(self._get(url))
        return {'list': vods, 'page': int(pg), 'pagecount': int(pg) + 1 if vods else int(pg),
                'limit': len(vods), 'total': 9999}

    def detailContent(self, ids):
        url = self._abs(ids[0])
        doc = pq(self._get(url) or '<html></html>')
        froms, urls = [], []
        for i, box in enumerate(doc('.stui-content__playlist, .playlist').items()):
            eps = ['%s$%s' % (a.text().strip() or str(j + 1), self._abs(a.attr('href')))
                   for j, a in enumerate(box('a').items()) if a.attr('href')]
            if eps:
                froms.append('线路%d' % (i + 1))
                urls.append('#'.join(eps))
        if not urls:
            froms, urls = ['默认'], ['播放$' + url]
        return {'list': [{'vod_id': ids[0], 'vod_name': doc('h1').text() or doc('title').text(),
                          'vod_pic': self._abs(doc('.stui-content__thumb img').attr('data-original') or ''),
                          'vod_content': doc('.desc, .detail-content').text(),
                          'vod_play_from': '$$$'.join(froms), 'vod_play_url': '$$$'.join(urls)}]}

    def searchContent(self, key, quick, pg='1'):   # ★ MuseTV 会传 pg，必须有默认值
        wd = quote(key)
        base = int(pg or '1')
        pages = list(range((base - 1) * self.SEARCH_PAGES + 1, base * self.SEARCH_PAGES + 1))
        got = {}
        with ThreadPoolExecutor(max_workers=len(pages)) as ex:
            futs = {ex.submit(lambda p: self._list(self._get(self.SEARCH_URL.format(host=self.host, wd=wd, pg=p))), p): p
                    for p in pages}
            try:
                for f in as_completed(futs, timeout=20):
                    try:
                        got[futs[f]] = f.result()
                    except Exception:
                        pass
            except Exception:       # as_completed 超时会抛 TimeoutError，不能让整个搜索报错
                pass
        vods = []
        for p in pages:
            vods.extend(got.get(p, []))
        return {'list': vods, 'page': base}

    def _play_url(self, html):
        """从播放页拿直链：MacCMS player_aaaa / 明文 m3u8。站点有加密时在这里解。"""
        m = re.search(r'player_\w+\s*=\s*(\{.*?\})\s*<', html, re.S)
        if m:
            try:
                d = json.loads(m.group(1))
                u = d.get('url', '')
                if d.get('encrypt') == 1:
                    from urllib.parse import unquote
                    u = unquote(u)
                elif d.get('encrypt') == 2:
                    from urllib.parse import unquote
                    u = unquote(base64.b64decode(u).decode('utf-8', 'ignore'))
                return u
            except Exception:
                pass
        m = re.search(r'(https?:[^"\'\s<>]+?\.m3u8[^"\'\s<>]*)', html)
        return m.group(1).replace('\\/', '/') if m else ''

    def playerContent(self, flag, id, vipFlags):
        if re.search(r'\.(m3u8|mp4|flv)', id):
            return {'parse': 0, 'url': id, 'header': self.headers}
        u = self._play_url(self._get(self._abs(id)))
        if u and re.search(r'\.(m3u8|mp4|flv)', u):
            return {'parse': 0, 'url': u, 'header': self.headers}
        # 拿不到直链：parse=1 把播放页交给壳嗅探
        return {'parse': 1, 'url': self._abs(id), 'header': self.headers}

    def liveContent(self, url):
        return ''

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4|flv)', url or ''))

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        # 现行返回：[状态码, MIME, 内容(str 或 bytes), 响应头 dict 或 None, 是否 base64(0/1)]
        # 后两个可省（壳只在长度够时才读），但别返回 [] 或 None —— 壳会直接越界/崩
        if param.get('type') == 'img':
            try:
                url = base64.b64decode(param.get('url', '')).decode()
                r = requests.get(url, headers=self.headers, timeout=10, verify=False)
                body = r.content    # 加密图片在这里解密，例如 AES-CBC：见 图片解密与代理/
                return [200, r.headers.get('Content-Type', 'image/jpeg'), body, None, 0]
            except Exception:
                pass
        return [404, 'text/plain', '', None, 0]

    def action(self, action):
        return ''

    def destroy(self):
        pass
