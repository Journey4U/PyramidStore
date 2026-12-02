# coding=utf-8
# MuseTV / FongMi 现行 py 源模板（苹果CMS v10 JSON 接口通用版）
# 配置：{"key":"py_demo","name":"示例","type":3,"api":"https://raw.githubusercontent.com/Journey4U/PyramidStore/main/template/template_maccms_api.py",
#        "searchable":1,"quickSearch":1,"filterable":0,
#        "ext":{"host":"https://example.com","path":"/api.php/provide/vod/"}}
import sys
import json
sys.path.append('..')
from base.spider import Spider


class Spider(Spider):
    host = ''
    path = '/api.php/provide/vod/'
    headers = {'User-Agent': 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36'}

    def getName(self):
        return 'maccms 模板'

    def init(self, extend=''):
        # MuseTV 把 config 里的 ext 原样传进来：字符串或 JSON 字符串
        try:
            cfg = json.loads(extend) if extend and extend.strip().startswith('{') else {}
        except Exception:
            cfg = {}
        if not cfg and extend and extend.startswith('http'):
            cfg = {'host': extend}
        self.host = cfg.get('host', self.host).rstrip('/')
        self.path = cfg.get('path', self.path)

    def _api(self, params):
        rsp = self.fetch(self.host + self.path, params=params, headers=self.headers, timeout=10)
        return rsp.json()

    def _vod(self, v):
        return {'vod_id': str(v.get('vod_id', '')), 'vod_name': v.get('vod_name', ''),
                'vod_pic': v.get('vod_pic', ''), 'vod_remarks': v.get('vod_remarks', '')}

    def homeContent(self, filter):
        data = self._api({'ac': 'list'})
        classes = [{'type_id': str(c['type_id']), 'type_name': c['type_name']} for c in data.get('class', [])]
        return {'class': classes, 'filters': {}}

    def homeVideoContent(self):
        data = self._api({'ac': 'detail', 'pg': '1'})
        return {'list': [self._vod(v) for v in data.get('list', [])[:20]]}

    def categoryContent(self, tid, pg, filter, extend):
        data = self._api({'ac': 'detail', 't': tid, 'pg': pg})
        return {'list': [self._vod(v) for v in data.get('list', [])],
                'page': int(data.get('page', pg)), 'pagecount': int(data.get('pagecount', 1)),
                'limit': int(data.get('limit', 20)), 'total': int(data.get('total', 0))}

    def detailContent(self, ids):
        data = self._api({'ac': 'detail', 'ids': ','.join(ids)})
        out = []
        for v in data.get('list', []):
            d = self._vod(v)
            d.update({'type_name': v.get('type_name', ''), 'vod_year': v.get('vod_year', ''),
                      'vod_area': v.get('vod_area', ''), 'vod_actor': v.get('vod_actor', ''),
                      'vod_director': v.get('vod_director', ''),
                      'vod_content': self.removeHtmlTags(v.get('vod_content', '') or ''),
                      # 线路用 $$$ 分隔；每集 "名$地址"，集之间用 #
                      'vod_play_from': v.get('vod_play_from', ''),
                      'vod_play_url': v.get('vod_play_url', '')})
            out.append(d)
        return {'list': out}

    def searchContent(self, key, quick, pg='1'):  # 现行壳会传 pg，必须有默认值
        data = self._api({'ac': 'detail', 'wd': key, 'pg': pg})
        return {'list': [self._vod(v) for v in data.get('list', [])], 'page': int(pg)}

    def playerContent(self, flag, id, vipFlags):
        direct = any(x in id for x in ('.m3u8', '.mp4', '.flv'))
        # parse=0 直链播放；parse=1 交给壳的解析/嗅探；jx=1 走配置里的 VIP 解析
        return {'parse': 0 if direct else 1, 'jx': 0, 'url': id, 'header': self.headers}

    def liveContent(self, url):
        return ''

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        # 现行返回：[状态码, MIME, 内容(str/bytes), 响应头dict或None, 是否base64(0/1)]
        return [404, 'text/plain', '', None]

    def action(self, action):
        return {}

    def destroy(self):
        pass
