# coding=utf-8
# 苹果CMS v10 网页站通用源（stui / mxpro 两套常见模板）—— MuseTV / FongMi 现行 py 写法
# 2026-12 由旧 py_voflix.py、py_zxzj.py 重写合并：两站都是苹果CMS 网页站，旧源写死了 2022 年的路径和选择器，
# 现在改成一个通用文件，靠 ext 换站：
#   - 分类：自动从首页导航抓 /vodtype/<id>.html（也可在 ext.classes 里写死）
#   - 列表：/vodshow/<tid>--------<pg>---.html（可用 ext.cate 改模板）
#   - 详情：按 /vodplay/<id>-<线路>-<集>.html 分组，线路名取页面的线路标签
#   - 搜索：/index.php/ajax/suggest（苹果CMS 自带 JSON 联想接口，带分页）
#   - 播放：player_aaaa 里 encrypt 0/1/2 直接解出直链（parse:0）；encrypt 3 等站方自定义加密、或不是直链的，交嗅探（parse:1）
# 配置（api 指向本文件，ext 换站）：
# {"key":"py_voflix","name":"voflix","type":3,"api":"https://raw.githubusercontent.com/Journey4U/PyramidStore/main/plugin/py_maccms_web.py",
#  "searchable":1,"quickSearch":1,"filterable":0,"ext":{"host":"https://www.voflix.com"}}
# {"key":"py_zxzj","name":"在线之家","type":3,"api":"https://raw.githubusercontent.com/Journey4U/PyramidStore/main/plugin/py_maccms_web.py",
#  "searchable":1,"quickSearch":1,"filterable":0,"ext":{"host":"https://www.zxzj.run","name":"在线之家"}}
# ext 可选键：name（显示名）、classes（[["1","电影"],…]）、cate（分类 URL 模板，含 {host}{tid}{pg}）、ua
import re
import sys
import json
import base64
from urllib.parse import quote, unquote

from lxml import etree
from pyquery import PyQuery as pq

sys.path.append('..')
from base.spider import Spider


class Spider(Spider):
    UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
    CATE = '{host}/vodshow/{tid}--------{pg}---.html'

    def getName(self):
        return self.name

    def init(self, extend=''):
        cfg = {}
        try:
            if isinstance(extend, dict):
                cfg = extend
            elif isinstance(extend, str) and extend.strip().startswith('{'):
                cfg = json.loads(extend)
            elif isinstance(extend, str) and extend.strip().startswith('http'):
                cfg = {'host': extend.strip()}
        except Exception:
            cfg = {}
        self.host = (cfg.get('host') or 'https://www.voflix.com').rstrip('/')
        self.name = cfg.get('name') or re.sub(r'^https?://(www\.)?', '', self.host)
        self.cate_tpl = cfg.get('cate') or self.CATE
        self.classes = cfg.get('classes') if isinstance(cfg.get('classes'), list) else None
        self.header = {'User-Agent': cfg.get('ua') or self.UA, 'Referer': self.host + '/',
                       'Accept-Language': 'zh-CN,zh;q=0.9'}

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def destroy(self):
        pass

    # ---------------- 工具 ----------------
    def _get(self, url, timeout=10):
        try:
            r = self.fetch(url, headers=self.header, timeout=timeout)
            r.encoding = 'utf-8'
            return r.text
        except Exception as e:
            self.log(f'maccms fetch fail {url}: {e}')
            return ''

    @staticmethod
    def _doc(html):
        try:
            # 手机上 lxml 不收 str（报 USC4），先转 bytes 并显式按 UTF-8 解析，避免中文乱码
            return pq(etree.HTML(html.encode('utf-8'), parser=etree.HTMLParser(encoding='utf-8'))) if html else pq('<html></html>')
        except Exception:
            return pq('<html></html>')

    def _abs(self, u):
        if not u:
            return ''
        if u.startswith('//'):
            return 'https:' + u
        if u.startswith('/'):
            return self.host + u
        return u

    def _items(self, html):
        doc, out, seen = self._doc(html), [], set()
        for a in doc('a[href*="/voddetail/"]').items():
            m = re.search(r'/voddetail/(\d+)\.html', a.attr('href') or '')
            if not m or m.group(1) in seen:
                continue
            pic = a.attr('data-original') or a.find('img').attr('data-original') or a.find('img').attr('data-src') or ''
            title = a.attr('title') or a.find('img').attr('alt') or ''
            if not pic or not title:
                continue          # 只要带封面的卡片，过滤导航/文字链
            seen.add(m.group(1))
            remark = a.find('.pic-text, .module-item-note, .note').text() or ''
            out.append({'vod_id': m.group(1), 'vod_name': title.strip(), 'vod_pic': self._abs(pic), 'vod_remarks': remark.strip()})
        return out

    # ---------------- 首页 / 分类 ----------------
    def homeContent(self, filter):
        if self.classes:
            return {'class': [{'type_id': str(c[0]), 'type_name': str(c[1])} for c in self.classes]}
        html = self._get(self.host + '/')
        classes, seen = [], set()
        for tid, name in re.findall(r'href="/vodtype/(\d+)\.html"[^>]*>\s*(?:<[^>]+>\s*)*([^<\s][^<]{0,15}?)\s*<', html):
            if tid not in seen:
                seen.add(tid)
                classes.append({'type_id': tid, 'type_name': name.strip()})
        return {'class': classes}

    def homeVideoContent(self):
        return {'list': []}   # 首页只请求一次（分类），推荐位不再单独联网

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        url = self.cate_tpl.format(host=self.host, tid=tid, pg=pg)
        html = self._get(url)
        vods = self._items(html)
        nums = [int(x) for x in re.findall(r'/vodshow/%s-[^"]*?(\d+)---\.html' % re.escape(str(tid)), html)]
        pc = max(nums + [pg]) if vods else pg
        if vods and pc == pg:
            pc = pg + 1
        return {'list': vods, 'page': pg, 'pagecount': pc, 'limit': len(vods), 'total': pc * max(1, len(vods))}

    # ---------------- 详情 ----------------
    def detailContent(self, ids):
        vid = ids[0]
        html = self._get(f'{self.host}/voddetail/{vid}.html')
        if not html:
            return {'list': []}
        doc = self._doc(html)
        title = (doc('h1').eq(0).text() or doc('title').text().split('-')[0]).strip()
        pic = doc('.stui-content__thumb img, .module-item-pic img, .detail-pic img').attr('data-original') or ''
        if not pic:
            m = re.search(r'data-original="([^"]+)"', html)
            pic = m.group(1) if m else ''
        content = (doc('.detail-content, .module-info-introduction-content, .detail-sketch').eq(0).text() or
                   (doc('meta[name="description"]').attr('content') or '')).strip()
        # 线路名：stui 用 .stui-pannel__head h3 / .stui-vodlist__head h3，mxpro 用 .module-tab-item span
        names = [x.text().strip() for x in doc('.module-tab-item span').items() if x.text().strip()]
        if not names:
            names = [x.text().strip() for x in doc('.stui-vodlist__head h3, .stui-pannel__head h3').items()
                     if x.text().strip() and '猜你' not in x.text() and '推荐' not in x.text()]
        groups = {}
        for a in doc('a[href*="/vodplay/"]').items():
            m = re.search(r'/vodplay/(\d+)-(\d+)-(\d+)\.html', a.attr('href') or '')
            if not m or m.group(1) != str(vid):
                continue
            ep = (a.text() or '').strip()
            if not ep or ep in ('立即播放', '播放', '在线播放'):
                continue
            g = groups.setdefault(int(m.group(2)), {})
            g.setdefault(m.group(0)[9:-5], ep.replace('#', ' ').replace('$', ' '))
        froms, urls = [], []
        for i, sid in enumerate(sorted(groups)):
            line = names[i] if i < len(names) else f'线路{sid}'
            if '网盘' in line:
                continue          # 网盘线路不是在线播放
            froms.append(line)
            urls.append('#'.join(f'{name}${key}' for key, name in groups[sid].items()))
        vod = {'vod_id': vid, 'vod_name': title, 'vod_pic': self._abs(pic), 'vod_content': content,
               'vod_play_from': '$$$'.join(froms), 'vod_play_url': '$$$'.join(urls)}
        return {'list': [vod]}

    # ---------------- 搜索 ----------------
    def searchContent(self, key, quick, pg='1'):
        pg = int(pg or 1)
        try:
            jo = json.loads(self._get(f'{self.host}/index.php/ajax/suggest?mid=1&wd={quote(key)}&page={pg}&limit=20') or '{}')
        except Exception:
            jo = {}
        vods = [{'vod_id': str(v.get('id')), 'vod_name': v.get('name', ''), 'vod_pic': self._abs(v.get('pic', '')),
                 'vod_remarks': ''} for v in jo.get('list') or []]
        return {'list': vods, 'page': pg, 'pagecount': int(jo.get('pagecount') or pg), 'total': int(jo.get('total') or len(vods))}

    # ---------------- 播放 ----------------
    def playerContent(self, flag, id, vipFlags):
        page = f'{self.host}/vodplay/{id}.html'
        html = self._get(page)
        m = re.search(r'player_[a-z]{4}\s*=\s*(\{.*?\})\s*</script>', html, re.S)
        url = ''
        if m:
            try:
                data = json.loads(m.group(1))
                url, enc = data.get('url', ''), str(data.get('encrypt', '0'))
                if enc == '1':
                    url = unquote(url)
                elif enc == '2':
                    url = unquote(base64.b64decode(url + '=' * (-len(url) % 4)).decode('utf-8', 'ignore'))
                elif enc != '0':
                    url = ''          # 站方自定义加密（如 encrypt 3），交给嗅探
            except Exception:
                url = ''
        head = {'User-Agent': self.header['User-Agent'], 'Referer': self.host + '/'}
        if re.search(r'\.(m3u8|mp4)(\?|$)', url or ''):
            return {'parse': 0, 'url': url, 'header': head}
        return {'parse': 1, 'url': page, 'header': head}

    def localProxy(self, param):
        return [404, 'text/plain', '']
