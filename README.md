# PyramidStore（Journey4U 整理版）

给 **MuseTV / FongMi 系壳子**用的 Python 影视源（`type:3` 的 py 爬虫）。

原仓库是 [UndCover/PyramidStore](https://github.com/UndCover/PyramidStore) 2022 年给旧 TVBox + Pyramid 插件写的，基类、配置写法、方法签名都已经跟不上现在的壳。2026-12 按 MuseTV 现行 Python 引擎（Chaquopy，Python 3.10）整体整理了一遍：能修的重写，修不了的删除，旧的 aar / apk / Replit 文件全部清掉。

## 现有的源

| 文件 | 内容 | 沙箱实测（2026-12-02，海外出口） | 备注 |
|---|---|---|---|
| `plugin/py_cctv.py` | 央视栏目：栏目大全（频道/分类/字母/年月筛选）+ 精选栏目 | 首页、分类、筛选、详情、搜索、播放全部通过 | 合并了旧 `py_cctv` 和 `py_cctv_full`；播放给多档画质 |
| `plugin/py_yixi.py` | 一席演讲 | 首页、分类（真实分页）、详情、搜索、播放全部通过 | 新增搜索；高清排第一 |
| `plugin/py_bilibili.py` | 哔哩哔哩：热门、排行榜、番剧、国创、电影、电视剧、纪录片、综艺、自定义关键词 | 首页、分类、详情、搜索、播放全部通过 | 合并了旧 `py_bilibili` / `py_bilivd` / `py_bilimd`；wbi 签名 + 游客 buvid；登录 cookie 放 ext（可选） |
| `plugin/py_maccms_web.py` | 苹果CMS 网页站通用源（stui / mxpro 模板），靠 ext 换站 | voflix、在线之家：分类、详情、搜索通过；播放交嗅探 | 取代旧 `py_voflix`、`py_zxzj`；两站的播放地址都是站方自定义加密（encrypt 3），所以走 `parse:1` 嗅探 |

> 沙箱走海外网络，结果只说明接口和解析逻辑是通的。**以国内真机为准**，尤其是嗅探播放和 B 站番剧（会员/地区限制的片子拿不到直链时也会退回嗅探）。

模板（写新源时复制改）：

| 文件 | 用途 |
|---|---|
| `template/template_maccms_api.py` | 苹果CMS v10 **JSON 接口**（`/api.php/provide/vod/`）通用源，ext 填 `{"host":"…"}` 就能用 |
| `template/template_html.py` | **HTML 网页站**模板：多域名测活 + 缓存、pyquery 解析、二级目录、图片/m3u8 本地代理（新返回格式）、Cloudflare 盾用 `browserFetch` 兜底 |

## 接入 MuseTV

把 [`py.json`](py.json) 里的 `sites` 条目合并进你的配置即可。要点：

- **`api` 必须填 `.py` 文件地址**（壳判断 Python 源的条件是 api 里含 `.py`）。旧写法 `"api":"py_xxx"` + `"ext":"…py?extend=…"` 已经不认了。
- **参数一律放 `ext`**（JSON 对象或字符串），壳会原样传给 `init()`。
- 国内访问 `raw.githubusercontent.com` 不稳，可以把 `.py` 下到设备上，用相对路径：`"api":"./py/py_cctv.py"`（相对于配置文件所在目录）。
- `py_maccms_web.py` 一个文件可以挂多个站，每个站一条配置、换 `ext.host` 即可：

```json
{"key":"py_zxzj","name":"在线之家(PY)","type":3,
 "api":"https://raw.githubusercontent.com/Journey4U/PyramidStore/main/plugin/py_maccms_web.py",
 "searchable":1,"quickSearch":1,"filterable":0,
 "ext":{"host":"https://www.zxzj.run","name":"在线之家"}}
```

- B 站想要更高画质或会员内容：`"ext":{"cookie":"SESSDATA=…; bili_jct=…"}`；`tags` 可以自定义关键词分类。

## 本地测试

```bash
pip install -r requirements.txt
python tools/run.py plugin/py_cctv.py                    # 跑 init→首页→分类→搜索→详情→播放
python tools/run.py plugin/py_maccms_web.py '{"host":"https://www.voflix.com"}' 繁花
```

`base/spider.py` 是 **MuseTV 壳内基类的原样拷贝**（壳里自带，手机上不用这个文件），`tools/com/` 是壳里 Java 对象的测试桩。`getCache/setCache`、`getProxyUrl`、`browserFetch` 这些依赖壳的接口在本地只会走兜底分支。

## 写源要点（MuseTV 现行 Python 引擎）

1. `searchContent(self, key, quick, pg='1')` —— 壳会传 `pg`，旧的两参数写法搜索必报错。
2. `regStr(reg, src)` 是**正则在前**（旧 Pyramid 是反的，不报错但静默拿空）；新写法建议直接用 `re.search`。
3. `fetch(url, params, cookies, headers, timeout=5…)` 位置参数变了，**一律用关键字参数**；默认超时只有 5 秒。
4. 基类没有 `postJson` / `xpText` 了：用 `self.post(url, json=…)` 和 lxml `xpath`；`loadModule(name)` 只收一个参数；依赖源用 `self.loadSpider('xxx')`，不再从 `init(extend)` 里拿 `extend[0]`。
5. `localProxy` 返回 `[code, mime, body, headers, base64]`（后两个可省），代理地址用 `self.getProxyUrl()`；旧的 action 字典格式不认。
6. 手机上 lxml 不收 Python str：先 `html.encode('utf-8')` 再给 pyquery / etree。
7. 首页尽量不联网或只请求一次（壳有首页限时）；每次请求给超时，失败返回空列表，不要抛异常。
8. 能拿到 m3u8/mp4 直链就 `parse:0` + 正确的 Referer/UA；嗅探 `parse:1` 只作兜底。多档画质可以把 `url` 写成 `["超清", u1, "高清", u2]`。
9. 有 Cloudflare 盾的站先试 `self.browserFetch(url)`（MuseTV 独有，壳用隐藏 WebView 过盾），原请求路径保留作兜底；`self.shieldState()` 返回 2 表示被封，换节点别重试。

## 2026-12 整理记录

**重写 / 合并**
- `py_cctv.py` ← 旧 `py_cctv.py` + `py_cctv_full.py`（精选栏目里删掉了接口只剩 1 条 2014 年数据的「等着我」）
- `py_yixi.py` ← 旧 `py_yixi.py`
- `py_bilibili.py` ← 旧 `py_bilibili.py` + `py_bilivd.py` + `py_bilimd.py`（旧版写死在源码里的 cookie 已删除）
- `py_maccms_web.py` ← 旧 `py_voflix.py`（站点改版，旧路径 `/show/`、`/detail/` 全部失效）+ `py_zxzj.py`（域名 zxzj.vip → zxzj.run）
- `base/spider.py` 换成 MuseTV 壳内基类；`run.py` → `tools/run.py`；`pyproject.toml` → `requirements.txt`；`py.json` 改成 MuseTV 格式

**删除**（旧文件都还在提交历史里，需要时从 `6c30eeb` 取回）

| 文件 | 原因 |
|---|---|
| `aar/*.aar`、`pyramid-*.apk` | 2022 年给旧 TVBox 嵌 Python 的插件和测试包，MuseTV 自带 Python 引擎，用不上 |
| `.replit`、`replit.nix`、`pyproject.toml` | Replit 在线调试环境，已改用 `tools/run.py` + `requirements.txt` |
| `local.json` | 旧离线配置（`file:///storage/emulated/0/plugin/`），写法已不兼容；离线用法见上文相对路径 |
| `list.md`、`spider.md`、`tutorial.md`、`tutorial/`、`img/` | 旧 Pyramid 教程和截图，内容已过时，要点并入本 README |
| `py_ali.py`、`py_ali_subtitle.py` | 阿里云盘已改名「阿里云盘 alipan」，开放接口变了，内置 token 早已作废 |
| `py_alist.py` | 指向几个个人 alist 盘，均已无法访问 |
| `py_gitcafe.py`、`py_pansou.py`、`py_yiso.py`、`py_zhaozy.py` | 网盘搜索站，全部依赖已失效的 `py_ali` 才能播放 |
| `py_douyu.py`、`py_huya.py` | 依赖第三方直播中转 live.yj1211.work，无法访问 |
| `py_genmov.py` | 域名已被停放（跳转到域名停放页） |
| `py_cyys.py` | 创艺影视 30dian.cn 首页 404 |
| `py_cokemv.py` | cokemv.me 现在强制登录才能看列表 |
| `py_czspp.py` | 厂长资源：旧域名不可达，新域名有站方自定义拦截页；无法验证，不留不能用的代码 |
| `py_3qu.py`、`py_gimytv.py`、`py_kunyu77.py`、`py_xmaomi.py` | 沙箱无法访问，2022 年的页面结构/接口无法核实；国内若还能打开，可参照 `template/` 重写 |
| `py_bilimd.py`、`py_bilivd.py`、`py_cctv_full.py`、`py_voflix.py`、`py_zxzj.py` | 已合并进上面的新文件 |
