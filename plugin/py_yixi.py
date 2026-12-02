# coding=utf-8
# 一席（yixi.tv 演讲）—— MuseTV / FongMi 现行 py 写法
# 2026-12 重写：补上搜索（yixi 自带搜索接口）、真实分页、多清晰度；去掉旧 Pyramid 的 localProxy。
# 配置：
# {"key":"py_yixi","name":"一席","type":3,"api":"https://raw.githubusercontent.com/Journey4U/PyramidStore/main/plugin/py_yixi.py",
#  "searchable":1,"quickSearch":1,"filterable":0}
import sys
import json

sys.path.append('..')
from base.spider import Spider


class Spider(Spider):
    HOST = 'https://yixi.tv'
    UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36'
    PAGE = 24

    def getName(self):
        return '一席'

    def init(self, extend=''):
        self.header = {'User-Agent': self.UA, 'Referer': self.HOST + '/'}

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def destroy(self):
        pass

    def _json(self, path, timeout=8):
        try:
            jo = self.fetch(self.HOST + path, headers=self.header, timeout=timeout).json()
            return jo.get('data') or {}
        except Exception as e:
            self.log(f'yixi fetch fail {path}: {e}')
            return {}

    @staticmethod
    def _vod(v):
        speaker = (v.get('speaker') or {}).get('name', '')
        return {'vod_id': str(v.get('id')), 'vod_name': v.get('title', ''), 'vod_pic': v.get('cover', ''),
                'vod_remarks': ' '.join(x for x in [speaker, v.get('time', '')] if x)}

    def homeContent(self, filter):
        classes = [{'type_id': '', 'type_name': '全部'}]
        for c in self._json('/api/site/category/?_=1').get('items') or []:
            classes.append({'type_id': str(c['id']), 'type_name': c['title']})
        return {'class': classes}

    def homeVideoContent(self):
        return {'list': []}   # 首页不联网

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        d = self._json(f'/api/site/speech/?page={pg}&page_size={self.PAGE}&category_id={tid}&order_by=0&_=1')
        vods = [self._vod(v) for v in d.get('items') or []]
        total = int(d.get('total') or 0)
        pc = max(1, (total + self.PAGE - 1) // self.PAGE) if total else pg
        return {'list': vods, 'page': pg, 'pagecount': pc, 'limit': self.PAGE, 'total': total}

    def detailContent(self, ids):
        sp = self._json(f'/api/site/speech/{ids[0]}/detail/?_=1').get('speech') or {}
        if not sp:
            return {'list': []}
        speaker = sp.get('speaker') or {}
        eps = []
        for u in sp.get('video_url') or []:
            if u.get('video_url'):
                link = u['video_url'].replace('http://cdn.yixi.tv/', 'https://cdn.yixi.tv/')
                eps.insert(0, f"{u.get('type_name') or '播放'}${link}")   # 接口按 标清→高清 排，倒过来让高清在前
        vod = {'vod_id': str(sp.get('id', ids[0])), 'vod_name': sp.get('title', ''), 'vod_pic': sp.get('cover', ''),
               'type_name': sp.get('first_category', ''), 'vod_remarks': sp.get('date', ''),
               'vod_actor': speaker.get('name', '') if isinstance(speaker, dict) else '',
               'vod_content': sp.get('titlelanguage', ''),
               'vod_play_from': '一席', 'vod_play_url': '#'.join(eps)}
        return {'list': [vod]}

    def searchContent(self, key, quick, pg='1'):
        pg = int(pg or 1)
        from urllib.parse import quote
        d = self._json(f'/api/site/search/?keyword={quote(key)}&page={pg}&page_size=20')
        vods = [{'vod_id': str(v.get('speech_id')), 'vod_name': v.get('title', ''), 'vod_pic': '', 'vod_remarks': '演讲'}
                for v in d.get('speech') or [] if v.get('speech_id')]
        return {'list': vods if pg == 1 else [], 'page': pg, 'pagecount': 1}   # 搜索接口不分页

    def playerContent(self, flag, id, vipFlags):
        return {'parse': 0, 'url': id, 'header': {'User-Agent': self.UA, 'Referer': self.HOST + '/'}}

    def localProxy(self, param):
        return [404, 'text/plain', '']
