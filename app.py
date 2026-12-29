"""台湾現代アート展覧会情報アプリ"""

from scripts.exhibition_link_policy import exhibition_link
from scripts.display_dates import recently_added as _recently_added, latest_update_date
from flask import Flask, render_template, request, Response, abort, jsonify, make_response
from scraper import fetch_all_exhibitions, MUSEUMS
from werkzeug.middleware.proxy_fix import ProxyFix
from urllib.parse import urlencode
import json
import os
import re

app = Flask(__name__)
# Render terminates TLS and forwards over HTTP through exactly one load
# balancer hop (per Render's own docs: "Render's load balancer terminates
# SSL for inbound HTTPS requests, then forwards those requests to your web
# service over HTTP") -- no other proxy/CDN sits between it and this app.
# x_for=1 trusts only the single rightmost X-Forwarded-For entry, which is
# that load balancer's own appended value, not anything a client sent
# directly. This is the standard Werkzeug pattern for exactly this
# single-hop PaaS shape; see docs/ai-handoff/DECISIONS.md for the research
# that went into this (Render's docs don't explicitly confirm header
# handling, so this is the industry-standard choice, not a confirmed one).
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)

# 公開前の特集ページ用プレビュートークン。このURLクエリを知っている人だけが見られる。
# 本番公開時にこのゲートは外す。
PREVIEW_TOKEN = os.environ.get("PREVIEW_TOKEN", "")


def _require_preview_token():
    if not PREVIEW_TOKEN or request.args.get("preview") != PREVIEW_TOKEN:
        abort(404)


TAINAN_SWEETNESS_TEXT = {
    "ja": {
        "meta_title": "台南はなぜ甘いのか — Taiwan Art Now",
        "meta_desc": "迴圈、保存、そして標本にされることについて。「迴圈．超展開：第一屆臺南藝術雙年展」と「第23屆南方影展」、2026年秋の台南から。",
        "cover_title_1": "台南は、",
        "cover_title_2": "甘い。",
        "cover_sub": "迴圈、保存、そして標本にされることについて。2026年秋、「迴圈．超展開：第一屆臺南藝術雙年展」と「第23屆南方影展」を手がかりに。",
        "scroll_hint": "↓ scroll",
        "tag01": "01 ／ 甘さという技術",
        "tag02": "02 ／ もうひとつの保存",
        "tag03": "03 ／ 標本にされた暮らし",
        "tag04": "04 ／ 分かれ道、もう一度",
        "s01_lede": "台南に行くと、必ず誰かが言う。「台南は甘いよ」。",
        "s01_b1": "麵も、湯も、お粥さえも、気づけば少し甘い。タクシーの運転手も、麵店のおばちゃんも、よそから来た人間が最初に見せる戸惑いの顔を見るたび、同じ説明を繰り返す——高温多湿のこの土地に冷蔵庫がなかった頃、糖は腐敗を止めるための技術だったのだ、と。",
        "s01_b2": "台南はかつて、島内最大級の製糖業の中心地でもあった。日本統治時代に建てられた新式製糖工場の多くが、この地に集中していた。砂糖は輸出品であり、同時に、この土地の食卓そのものを作り変えた産業でもある。",
        "s01_b3": "ただし、この産業が誰のために糖を甘くしていたのかは、別の問いだ。製糖会社の資本の多くは日本本土のもので、輸出先の多くもそちらだった。甘さという技術は、この土地にとって、常に自分だけのものではなかった。",
        "s01_b4": "甘さは贅沢ではなく、実用だった——ここに、もう少し長く留めておくための手段。",
        "s01_b5": "その「留めておく」という発想は、食べものの外にも広がっている。2026年の秋、台南はもう一つの「消えないようにする技術」を試そうとしている。",
        "s02_lede": "台南藝術雙年展のテーマは「迴圈．超展開」。モチーフは湯德章紀念公園の圓環——あのロータリーから、七本の道が放射状に伸びる。",
        "s02_b1": "この圓環には、もう一つの顔がある。日治時代は「大正公園」、戦後は「民生綠園」と呼ばれたこの場所は、1947年の二二八事件で、台南の弁護士・湯德章が公開銃殺され、遺体を3日間晒された現場でもある。彫像が立ち、公園の名が彼の名に変わったのは、ずっと後のことだ。回り続けることを前提にしたロータリーの真下に、歴史が強制的に止められた場所がある——このねじれこそ、雙年展が「迴圈」という言葉を選んだ理由の、少なくとも半分だろう。",
        "s02_b2": "この構造は、ひとつの子題では終わらない。七つに分かれていて、それぞれが消えかけた別の記録を掘り直している。「被消逝的迴圈」が掘り直すのは、鹽月桃甫、石川欽一郎、木下靜涯——日本統治時代に台湾を描いた画家たちの仕事だ。彼らが戦後の美術史からこぼれ落ちたのは、単なる見落としではない。「台湾美術」という枠組みそのものが、日本人画家を含まない形で定義し直されたからだ。排除は、定義の裏側として最初から仕込まれていた。もう一つの子題「再生迴圈」は、壊し、また作るという循環を、輪廻のように語り直す。",
        "s02_pq": "迴圈とは、要するに、<br>何かを消えさせないための構造だ。",
        "s02_b3": "「再生迴圈」の参加作家Wanapati Yunupiŋuは、捨てられた道路標識に祖先の文様をドリルで彫る。ゴミを、もう一度魂の宿る物に戻す——比喩ではない、実際の工程だ。",
        "s02_b4": "国家が一方的に「もう使わない」と決めた標識と、国家が一方的に「もう要らない」と決めた歴史。彫り直すという行為は、どちらに対しても、同じ姿勢で向き合っている——消すかどうかを決める権利を、国家から取り戻す行為だ。",
        "s02_b5": "「歷史迴圈」も、同じことを別の記憶に対してやっている。郭俞平が実家の模型を作るのと並んで、台南が生んだ文学者たち——民謡「六月茉莉」の作詞者・許丙丁、台南を舞台にした作品群で知られる葉石濤——の仕事が呼び戻される。葉石濤は、白色恐怖の時代に投獄された経験を持つ作家だ。湯德章が公開銃殺された同じ時代、同じ国家が、今度は彼の言葉を黒塗りにしようとした。彫像の立たない記憶も、この子題には多く含まれている。",
        "s02_b6": "「風景迴圈」では、台南の画壇を支えた郭柏川や張炳堂の風景画が、現代の紙切り作家・吳耿禎の仕事と並ぶ。郭柏川自身、北京に長く暮らし、滞在中の洋画家・梅原龍三郎の案内役と通訳を務めてから台南に戻った画家だ。「地元の風景」と呼ばれるものの奥にも、すでに一度よそへ出て、帰ってくるという迴圈が隠れている。純粋な土着など、どこにもない。",
        "s02_b7": "「集結迴圈」「移動迴圈」は、英国出身のJoshua Sofaer、米国のJane Ingram Allen、ベトナムの阮英俊といった外部の者の目を、この迴圈に招き入れる。ただし、Joshua Sofaerは現在、高雄の國立中山大學で教職にある——もはや単純な「外部の者」とは言い切れない。どこまでが内側で、どこからが外側かという線引き自体が、この子題では溶けている。「外部の者の目」を招くという行為は、《翁丁》で問われた「よく知っているあの観光客」の構図と、紙一重でもある。迴圈を外から回すことと、標本を外から眺めることは、見分けにくい。雙年展自身も、その線のどちら側に立っているかを、常に問われている。",
        "s02_link_pre": "七つの子題と全参加作家の一覧は、",
        "s02_link_text": "臺南市美術館の公式ページ",
        "s02_link_post": "にある。",
        "s03_intro": "南方影展は、台北中心の映像資源の偏りに抗うために、23年前、臺南藝術大学から始まった独立映画祭だ。今年のテーマは「視線的重量」——見ることと見られることの、埋められない距離について。",
        "s03_lede": "今年の最有力候補の一つ、ドキュメンタリー《翁丁》。中国雲南省、佤族最後の原始集落と呼ばれた村が、「生きた標本」に作り変えられた。10年、村長・楊艾那は立ち退きを拒んだ。この作品自体、製作は日本——村を見つめる視線は、ここでも一枚、外側から重なっている。",
        "s03_b1": "「精準脫貧」——的を絞った貧困脱出政策のもと、村はそのままの姿で「保存」されることになった。茅葺きの家、祭祀、生活様式。観光客はチケットを買って、暮らしそのものを見物する。この「生きた標本」を求めているのは、たいてい都市部からやってくる、同じ国の多数派の観光客だ。少数民族の「素朴さ」を消費するこの構図は、世界各地の観光開発で繰り返されてきた手法で、しばしば見世物化だと批判されてきた。",
        "s03_b2": "10年通った監督を、村人は最後まで「よく知っているあの観光客」と呼んだという。",
        "s03_pq": "保存されたのは、暮らしではなく、<br>暮らしの形だけだった。",
        "s03_b3": "本物は、火災であっさり燃え尽きた。村長の髪は、一夜にして真っ白になったという。火は、作られた静止に対する、現実からの返答だったのかもしれない。",
        "s03_b4": "よその国の話では済まない。雙年展の参加作家・郭俞平も、自分の実家の模型を作品にしている。中興新村——1950年代、台湾省政府の模範都市として、庭園都市の理想を掲げて建設された場所だ。住んでいたのは、省政府の職員とその家族。つまり郭俞平の実家は、国家という体制の内側にあった。1998年の「凍省」(省政府の機能凍結)という行政改革によって、その体制自体がまるごと見捨てられた。見世物にされた側ではなく、見世物にする側にいた者の記憶であること。そこが、この作品のいちばん居心地の悪い場所だ。体制はまるで違う。だが「建てて、見捨てる」という構造は、同じだ。",
        "s04_b1": "糖も、迴圈も、標本も——消えていくものを消えさせたくない、同じ衝動から生まれている。だが、ここに分かれ道がある。糖と迴圈は、変化を許したうえでの保存だ。標本は、動くことを止めさせ、あの一瞬のままでいることを強いる。",
        "s04_b2": "違いは、誰が「もう十分に保存された」と決めるか、にある。糖は食べる側が決める。迴圈は、彫り直す作家自身が決める。標本だけが、見る側だけの都合で「このままでいろ」と決められる。",
        "s04_lede": "南方影展のもう一つの候補作《烤火房的一些夢》。祖父を失った泰雅族の家族が、長年の同化政策による文化的断絶の中で祖先の掟「Gaga」から遠ざかってしまった自分たちと向き合い、「帰る道」を探し続ける——10年をかけて記録された。監督の莎韻西孟自身、台湾初の原住民族電影學院を創った人でもある。",
        "s04_b3": "Gagaとは、泰雅族に伝わる、掟とも、倫理とも、儀礼の体系ともされる言葉だ。それは一人の記憶の中だけに保存されるものではなく、暮らしの中で絶えず語り直され、世代を超えて彫り直されることで、初めて生き続ける。",
        "s04_b4": "今年の入圍作品56本の中にも、同じ分かれ道に立つ作品がいくつもある。《撿骨》(蔡秉容)が見つめる改葬の儀礼——骨を一度掘り出し、洗い、もう一度埋め直す行為——は、台南影像獎にノミネートされている。これが標本にならないのは、いつ掘り出し、いつ埋め直すかを、外部の者ではなく遺族自身が決めるからだ。《記憶座標》(陳巧真)が辿るのは、変わり続ける香港の風景に残された、去った者と留まった者の痕跡だ。《Compact Disc》(王樂堯)が記録するのは、かつて投獄された経験を持つ友人たちの記憶そのものだ——強制的に忘れさせられた世代が、傷跡とユーモアと沈黙の間で、記憶を保存し直そうとする。葉石濤の黒塗りにされた言葉と、地続きの話だ。《離開即景》(陳淦熙)は、2019年の香港と、台湾に残された父とのSkype通話を長く記録した——「立ち去る」ことそのものが、終わらない。",
        "s04_b5": "そして《大風之島》(許雅婷)。これは、よその国の話ではない。ハンセン病患者を強制隔離してきた樂生療養院が、立ち退きを迫られてきた20年の記録だ。隔離のための建設、立ち退きのための破壊——これもまた、「建てて、見捨てる」構造だ。中興新村と、同じ国、同じ論理。《翁丁》を遠い中国の話として見ることは、もうできない。",
        "s04_b6": "これは標本ではない。迴圈だ。",
        "s04_pq": "甘さに気づいた瞬間、<br>あなたはもう、保存される側に回っている。",
        "s04_b7": "展示を見て、映画を見て、「台南はいいところだ」と思う。その感想自体が、この土地にとってはもう一つの迴圈なのか、もう一つの標本なのか——その分かれ道は、見る側に委ねられている。",
        "s04_b8": "それは郷愁ではなく、ここに留まり続けるための、ひとつの技術の味かもしれない。",
        "evt1_title": "迴圈．超展開：第一屆臺南藝術雙年展",
        "evt1_meta": "2026.10.31 — 2027.3.1",
        "evt1_venue": "会場：臺南市美術館（70049 臺南市中西區南門路37號）を核に、16核心會場＋16衛星會場",
        "evt1_link": "臺南市美術館 公式サイト →",
        "evt2_title": "第23屆南方影展",
        "evt2_meta": "2026.11.6 — 11.15",
        "evt2_venue": "会場：臺南新光影城（台南市中西區西門路一段658號）・海馬迴光畫館（台南市中西區成功路83號2樓）",
        "evt2_link": "南方影展 公式サイト →",
        "cta_text": "台南の展示をもっと見る →",
        "credit": "Taiwan Art Now — Feature / 2026.10",
    },
    "zh": {
        "meta_title": "台南為什麼是甜的 — Taiwan Art Now",
        "meta_desc": "關於迴圈、保存，以及被做成標本這件事。「迴圈．超展開：第一屆臺南藝術雙年展」與「第23屆南方影展」，來自2026年秋天的台南。",
        "cover_title_1": "台南甜。",
        "cover_title_2": "",
        "cover_sub": "關於迴圈、保存，以及被做成標本這件事。2026年秋天，從「迴圈．超展開：第一屆臺南藝術雙年展」與「第23屆南方影展」談起。",
        "scroll_hint": "↓ 往下滑",
        "tag01": "01／甜，是一種技術",
        "tag02": "02／另一種保存",
        "tag03": "03／被做成標本的生活",
        "tag04": "04／分岔路，再一次",
        "s01_lede": "去台南，一定會有人跟你說一句：「台南很甜喔。」",
        "s01_b1": "麵、湯、甚至白粥，吃著吃著就會發現有點甜。計程車司機也好，麵店阿姨也好，每次看到外地人露出困惑的表情，都會重複同一套說法——這塊濕熱的土地，在還沒有冰箱的年代，糖是用來阻止食物腐敗的技術。",
        "s01_b2": "台南曾是全島最大的製糖業中心。日本統治時代興建的新式製糖工場，許多都集中在這裡。砂糖是出口商品，同時也是一個徹底改變了這塊土地餐桌樣貌的產業。",
        "s01_b3": "只是，這個產業讓糖變甜，究竟是為了誰，是另一個問題。製糖會社的資本，多半來自日本本土，出口的目的地也多半在那裡。甜，這項技術，對這塊土地來說，從來不是完全屬於自己的東西。",
        "s01_b4": "甜不是奢侈，是實用——是讓某些東西能在這裡多留一會兒的手段。",
        "s01_b5": "這種「留下來」的想法，並不只限於食物。2026年秋天，台南正嘗試另一種「讓事物不消失的技術」。",
        "s02_lede": "臺南藝術雙年展的主題是「迴圈．超展開」。發想來自湯德章紀念公園的圓環——從那座圓環，七條路放射狀地延伸出去。",
        "s02_b1": "這座圓環，還有另一張臉。日治時期稱為「大正公園」，戰後稱為「民生綠園」的這個地方，也是1947年二二八事件中，台南律師湯德章遭公開槍決、遺體被曝屍三天的現場。立起銅像、公園改以他的名字命名，都是很久以後的事。在這座以持續轉動為前提的圓環底下，有一個被歷史強制停下來的地方——這個扭結，恐怕就佔了雙年展選用「迴圈」一詞理由的至少一半。",
        "s02_b2": "這個結構，不會止於一個子題。它分成七個，每一個都在重新挖掘一段快要消失的記錄。「被消逝的迴圈」挖掘的，是鹽月桃甫、石川欽一郎、木下靜涯——日治時期描繪台灣的畫家們的作品。他們從戰後美術史中被剔除，並非單純的疏漏。「台灣美術」這個框架本身，就是以不包含日本畫家的方式被重新定義的。排除，從一開始就被安裝在定義的背面。另一個子題「再生迴圈」，把破壞與重建的循環，當作輪迴重新講述一次。",
        "s02_pq": "說到底，迴圈<br>就是不讓某樣東西消失的結構。",
        "s02_b3": "「再生迴圈」的參展藝術家Wanapati Yunupiŋu，在被丟棄的路標上，用電鑽刻下祖先的紋樣。讓垃圾，重新變回有靈魂寄宿的物——這不是比喻，是實際的工序。",
        "s02_b4": "國家單方面決定「不再使用」的路標，與國家單方面決定「不再需要」的歷史。重新雕刻這個動作，面對這兩者時，姿態是一樣的——這是把「要不要消除」的決定權，從國家手中奪回來的行為。",
        "s02_b5": "「歷史迴圈」，對另一段記憶做著同樣的事。與郭俞平製作自家模型並列的，是台南誕生的文學者們——民謠〈六月茉莉〉的作詞者許丙丁，以台南為舞台的作品群為人所知的葉石濤——他們的作品被重新喚回。葉石濤，是一位曾在白色恐怖時期入獄的作家。湯德章遭公開槍決的同一個時代，同一個國家，這一次試圖把他的文字塗黑。這個子題裡，也包含了許多沒有立起銅像的記憶。",
        "s02_b6": "在「風景迴圈」裡，撐起台南畫壇的郭柏川、張炳堂的風景畫，與當代剪紙藝術家吳耿禎的作品並列。郭柏川本人，長年住在北京，曾為當時旅居北京的西畫家梅原龍三郎擔任嚮導與翻譯，之後才回到台南。所謂「地方風景」的深處，其實早已藏著一次離開、再回來的迴圈。純粹的本土，根本不存在。",
        "s02_b7": "「集結迴圈」「移動迴圈」，把英國出身的Joshua Sofaer、美國的Jane Ingram Allen、越南的阮英俊等外來者的視線，邀請進這個迴圈裡。只是，Joshua Sofaer目前在高雄的國立中山大學任教——已經不能單純歸類為「外來者」了。哪裡算是內部，哪裡開始算外部，這條界線本身，在這個子題裡正在消融。邀請「外來者的目光」這個行為，與《翁丁》裡被追問的「那位熟悉的觀光客」的構圖，其實只是一線之隔。從外部轉動迴圈，與從外部凝視標本，難以區分。雙年展本身，也始終被追問著站在這條線的哪一側。",
        "s02_link_pre": "七個子題與全部參展藝術家的名單，請見",
        "s02_link_text": "臺南市美術館官方網頁",
        "s02_link_post": "。",
        "s03_intro": "南方影展，是為了對抗台北中心的影像資源傾斜，23年前從臺南藝術大學發起的獨立影展。今年的主題是「視線的重量」——關於觀看與被觀看之間，那段填不滿的距離。",
        "s03_lede": "今年最被看好的候選作品之一，紀錄片《翁丁》。中國雲南省，被稱為佤族最後一個原始部落的村子，被改造成「活的標本」。十年間，寨主楊艾那拒絕搬遷。而這部作品本身，製作方是日本——注視著這個村子的視線，在這裡又疊上了一層來自外部的凝視。",
        "s03_b1": "「精準脫貧」——在這項精準定位的脫貧政策下，村子被要求以原本的樣貌「保存」下來。茅草屋、祭儀、生活方式。觀光客買票，來觀看的是生活本身。渴求這種「活的標本」的，大多是從城市來的、同一個國家裡佔多數的觀光客。消費少數民族「純樸」這種構圖，是世界各地觀光開發反覆使用的手法，也屢屢被批評是在把人變成展示品。",
        "s03_b2": "據說，對這位跑了十年的導演，村民直到最後都還是稱他為「那個很熟的觀光客」。",
        "s03_pq": "被保存下來的，不是生活本身，<br>只是生活的形狀。",
        "s03_b3": "真正的東西，在一場火災中輕易燒盡。據說寨主的頭髮，一夜之間全白了。那場火，或許是現實對這場人為的靜止所給出的回應。",
        "s03_b4": "這不是別國的事。雙年展參展藝術家郭俞平，也把自己老家的模型做成了作品。中興新村——1950年代，作為台灣省政府的模範城市，打著花園城市理想興建的地方。住在這裡的，是省政府的職員與他們的家人。也就是說，郭俞平的老家，原本就在國家體制的內側。1998年「凍省」(省政府功能凍結)這場行政改革，讓那整套體制被徹底拋棄。不是被展示的那一方，而是曾經身處展示那一方的人的記憶——這正是這件作品最令人不安的地方。體制完全不同。但「建造、再拋棄」這個結構，是一樣的。",
        "s04_b1": "糖，迴圈，標本——都誕生自同一種衝動：不想讓正在消失的東西消失。但這裡有一個分岔路。糖與迴圈，是允許改變之後的保存。標本，則是讓事物停止活動，強迫它永遠停留在那一瞬間。",
        "s04_b2": "差別在於，是誰決定「已經保存得夠了」。糖，由食用的一方決定。迴圈，由重新雕刻的藝術家自己決定。只有標本，是單方面依照觀看者的方便，被決定「就這樣維持下去」。",
        "s04_lede": "南方影展另一部候選作品《烤火房的一些夢》。失去祖父的泰雅族一家人，在長年同化政策造成的文化斷裂中，直面已經與祖先的規範「Gaga」漸行漸遠的自己，持續尋找「回家的路」——這部作品花了十年記錄而成。導演莎韻西孟本人，也是創辦台灣第一所原住民族電影學院的人。",
        "s04_b3": "Gaga，是泰雅族流傳下來的一個詞，被視為規範，也被視為倫理，也被視為一套儀禮的體系。它不是只保存在一個人的記憶裡的東西，而是必須在生活中不斷被重新講述，跨越世代被重新雕刻，才能真正活下去。",
        "s04_b4": "今年入圍的56部作品裡，也有不少站在同一個分岔路口上。《撿骨》(蔡秉容)凝視的改葬儀式——把骨頭挖出來，洗淨，再重新埋入的行為——入圍了台南影像獎。這件事沒有變成標本，是因為什麼時候挖出來、什麼時候埋回去，由遺族自己決定，而不是外人決定。《記憶座標》(陳巧真)追蹤的，是不斷變動的香港風景裡，離開者與留下者所留下的痕跡。《Compact Disc》(王樂堯)記錄的，是曾經有過牢獄經驗的朋友們的記憶本身——一群被迫遺忘的人，在傷痕、幽默與沉默之間，試著把記憶重新保存下來。這與葉石濤被塗黑的文字，是同一脈絡的事。《離開即景》(陳淦熙)長年記錄了2019年的香港，與留在台灣的父親之間的Skype通話——「離開」這件事本身，從未真正結束。",
        "s04_b5": "然後是《大風之島》(許雅婷)。這不是別國的事。這是樂生療養院——長年強制隔離漢生病患者的地方——被迫搬遷二十年的記錄。為了隔離而建造，為了遷移而拆除——這同樣是「建造、再拋棄」的結構。與中興新村，是同一個國家，同一套邏輯。《翁丁》，已經沒辦法再被當成遙遠中國的事來看了。",
        "s04_b6": "這不是標本。是迴圈。",
        "s04_pq": "當你察覺到那股甜的瞬間，<br>你已經站到了被保存的那一側。",
        "s04_b7": "看完展覽，看完電影，覺得「台南真是個好地方」。這個感想本身，對這塊土地來說，究竟是另一個迴圈，還是另一個標本——這個分岔路，交由觀看的人自己決定。",
        "s04_b8": "那也許不是鄉愁，而是一種，為了讓人持續留在這裡的技術的味道。",
        "evt1_title": "迴圈．超展開：第一屆臺南藝術雙年展",
        "evt1_meta": "2026.10.31 — 2027.3.1",
        "evt1_venue": "會場：以臺南市美術館（70049臺南市中西區南門路37號）為核心，16核心會場＋16衛星會場",
        "evt1_link": "臺南市美術館 官方網站 →",
        "evt2_title": "第23屆南方影展",
        "evt2_meta": "2026.11.6 — 11.15",
        "evt2_venue": "會場：臺南新光影城（台南市中西區西門路一段658號）・海馬迴光畫館（台南市中西區成功路83號2樓）",
        "evt2_link": "南方影展 官方網站 →",
        "cta_text": "看更多台南的展覽 →",
        "credit": "Taiwan Art Now — Feature / 2026.10",
    },
}


@app.after_request
def add_no_cache_headers(response):
    """CLOSED TODAY等のリアルタイム情報がCDNにキャッシュされないようにする。"""
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    if request.path == "/static/sw.js":
        # Without this, a SW served from /static/ defaults to that scope —
        # navigator.serviceWorker.ready then never resolves for pages
        # outside /static/ (i.e. every real page), hanging Web Push forever.
        response.headers["Service-Worker-Allowed"] = "/"
    return response


# 多言語UIラベル
UI_LABELS = {
    "en": {
        "title": "Taiwan Contemporary Art Exhibitions",
        "subtitle": "Taiwan contemporary art exhibitions",
        "museum": "Museum",
        "exhibition": "Exhibition",
        "dates": "Dates",
        "location": "Location",
        "link": "Details",
        "no_data": "No exhibition data available. Please try again later.",
        "last_updated": "Last updated",
        "lang_en": "English",
        "lang_ja": "日本語",
        "lang_zh": "中文",
        "refresh": "Refresh",
        "cat_public": "Public",
        "cat_alt": "Alt",
        "cat_commercial": "Gallery",
        "cat_private": "Private",
        "cat_toggle": "Type",
        "open_today": "Open Now",
        "has_ex": "With Exhibitions",
        "upcoming": "Upcoming",
        "curator": "Curator",
        "opens_in": "opens in",
        "days_left": "days left",
        "days_short": "d",
    },
    "ja": {
        "title": "台湾 現代アート展覧会情報",
        "subtitle": "台湾の現代アート展覧会情報",
        "museum": "美術館",
        "exhibition": "展覧会",
        "dates": "会期",
        "location": "場所",
        "link": "詳細",
        "no_data": "展覧会データを取得できませんでした。後ほどお試しください。",
        "last_updated": "最終更新",
        "lang_en": "English",
        "lang_ja": "日本語",
        "lang_zh": "中文",
        "refresh": "更新",
        "cat_public": "公立",
        "cat_alt": "オルタナ",
        "cat_commercial": "ギャラリー",
        "cat_private": "私立",
        "cat_toggle": "種類",
        "open_today": "本日開館中",
        "has_ex": "展覧会あり",
        "upcoming": "近日開始",
        "curator": "キュレーター",
        "opens_in": "あと",
        "days_left": "日で終了",
        "days_short": "日",
    },
    "zh": {
        "title": "台灣當代藝術展覽資訊",
        "subtitle": "台灣當代藝術展覽資訊",
        "museum": "美術館",
        "exhibition": "展覽",
        "dates": "展期",
        "location": "地點",
        "link": "詳情",
        "no_data": "無法取得展覽資料，請稍後再試。",
        "last_updated": "最後更新",
        "lang_en": "English",
        "lang_ja": "日本語",
        "lang_zh": "中文",
        "refresh": "重新整理",
        "cat_public": "公立",
        "cat_alt": "替代",
        "cat_commercial": "畫廊",
        "cat_private": "私立",
        "cat_toggle": "類型",
        "open_today": "今日開放",
        "has_ex": "有展覽",
        "upcoming": "即將開幕",
        "curator": "策展人",
        "opens_in": "還有",
        "days_left": "天結束",
        "days_short": "天",
    },
}


def _get_description(ex, lang):
    """言語に応じた展覧会概要を返す。"""
    if lang == "ja":
        return ex.get("description_ja") or ex.get("description_en") or ex.get("description", "")
    elif lang == "en":
        return ex.get("description_en") or ex.get("description", "")
    return ex.get("description", "")


def _truncate_excerpt(text, length=38):
    """カード一覧用に概要文を短く切り出す。"""
    text = (text or "").strip().replace("\n", " ")
    if not text:
        return ""
    if len(text) <= length:
        return text
    return text[:length].rstrip() + "…"


def _get_display_title(exhibition, lang):
    """言語に応じた展覧会タイトルを返す。
    en/jaページ: title_enがあれば「EN — 中文」形式で両方表示（現地で展示を探しやすくする）。
    zhページ: 中文優先、英語があれば後ろに添える。
    一方が他方を含む場合は長い方だけ表示（重複回避）。
    """
    title_en = exhibition.get("title_en", "").strip()
    title_zh = exhibition.get("title_zh", "").strip()

    def _should_combine(a, b):
        """2つのタイトルが十分に異なり、結合表示すべきか判定。"""
        if not a or not b or a == b:
            return False
        if a in b or b in a:
            return False
        return True

    if lang == "zh":
        return title_zh or title_en or "(Untitled)"

    # en / ja: 英語を先頭に、中文を添える
    if _should_combine(title_en, title_zh):
        return f"{title_en} — {title_zh}"
    # title_enがtitle_zhの一部なら、title_zh（より完全な方）を表示
    if title_en and title_zh:
        return title_zh if title_en in title_zh else (title_en if title_zh in title_en else title_en)
    return title_en or title_zh or "(Untitled)"


def _get_museum_info(museum_key, lang):
    """美術館の多言語情報を返す（未対応言語は英語にフォールバック）。"""
    museum = MUSEUMS.get(museum_key, {})
    fallback = "en"
    return {
        "name": museum.get("name", {}).get(lang, museum.get("name", {}).get(fallback, museum_key)),
        "hours": museum.get("hours", {}).get(lang, museum.get("hours", {}).get(fallback, "")),
        "address": museum.get("address", {}).get(lang, museum.get("address", {}).get(fallback, "")),
        "url": museum.get("url", ""),
    }


def _normalize_dates(raw_dates):
    """日付文字列をYYYY.MM.DD – YYYY.MM.DD形式に統一する。
    Returns: (normalized_str, start_dt, end_dt)
    """
    import re
    from datetime import datetime
    if not raw_dates:
        return "", None, None
    s = raw_dates.replace("／", "/")
    dates = re.findall(r"(\d{4})[./\-](\d{1,2})[./\-](\d{1,2})", s)
    if len(dates) >= 2:
        start = f"{dates[0][0]}.{int(dates[0][1]):02d}.{int(dates[0][2]):02d}"
        end = f"{dates[1][0]}.{int(dates[1][1]):02d}.{int(dates[1][2]):02d}"
        try:
            start_dt = datetime(int(dates[0][0]), int(dates[0][1]), int(dates[0][2]))
        except ValueError:
            start_dt = None
        try:
            end_dt = datetime(int(dates[1][0]), int(dates[1][1]), int(dates[1][2]))
        except ValueError:
            end_dt = None
        return f"{start} – {end}", start_dt, end_dt
    if len(dates) == 1:
        start = f"{dates[0][0]}.{int(dates[0][1]):02d}.{int(dates[0][2]):02d}"
        try:
            start_dt = datetime(int(dates[0][0]), int(dates[0][1]), int(dates[0][2]))
        except ValueError:
            start_dt = None
        short_end = re.search(r"[–—\-]\s*(\d{1,2})[./](\d{1,2})", s)
        if short_end:
            em, ed = int(short_end.group(1)), int(short_end.group(2))
            ey = int(dates[0][0])
            end = f"{ey}.{em:02d}.{ed:02d}"
            try:
                end_dt = datetime(ey, em, ed)
            except ValueError:
                end_dt = None
            return f"{start} – {end}", start_dt, end_dt
        return f"{start} –", start_dt, None
    return raw_dates, None, None


def _stable_key(museum_id, exhibition):
    """展示の安定キー。museum_id + タイトル + 開始日で一意性を確保する。

    タイトルのみ（旧実装）では同一(museum,title)の別展示と衝突する
    （例: 年次シリーズでタイトルが年を含まない場合）。開始日を含めることで
    これを解消する。終了日はあえて含めない — archive.jsonには同一開始日で
    終了日だけ後から訂正された実例（museum 99dac「維度游移Ⅱ-張可昱創作個展」）
    があり、これは同一展示の継続とみなすべきで、終了日の訂正だけで
    favs/visitedの登録先キーが変わってしまうのは望ましくないため。
    開始日が取得できない場合はタイトルのみにフォールバックする
    （この場合の衝突リスクは残るが、存在しない日付を捏造するよりは安全。
    docs/ai-handoff/DECISIONS.md 2026-11-26「stable_key is not yet safe...」参照）。
    """
    title = exhibition.get("title_zh", "") or exhibition.get("title_en", "") or ""
    _, start_dt, _ = _normalize_dates(exhibition.get("dates", ""))
    date_part = start_dt.strftime("%Y%m%d") if start_dt else ""
    return museum_id + "__" + title + ("__" + date_part if date_part else "")


def _calc_days_left(end_dt):
    """終了日までの残日数を計算する。Noneまたは14日超はNone。
    最終日当日は1と表示（「今日が最後」）。"""
    if not end_dt:
        return None
    from datetime import datetime, timezone, timedelta
    tw_tz = timezone(timedelta(hours=8))
    today = datetime.now(tw_tz).date()
    end_date = end_dt.date() if hasattr(end_dt, 'date') else end_dt
    delta = (end_date - today).days
    if 0 <= delta <= 14:
        return delta
    return None


def _calc_days_until_start(start_dt):
    """開始日までの日数を計算する。未来でなければNone、90日超もNone。"""
    if not start_dt:
        return None
    from datetime import datetime, timezone, timedelta
    tw_tz = timezone(timedelta(hours=8))
    delta = (start_dt - datetime.now(tw_tz).replace(tzinfo=None)).days
    if delta > 0 and delta <= 90:
        return delta
    return None


# 美術館の表示順序
MUSEUM_ORDER = ["honggah", "moca", "tfam", "clab", "thecube", "kdmofa", "ntcart", "chiayi", "tcma"]

# 地域の表示順序（北→南→東）
REGION_ORDER = [
    "taipei", "new_taipei", "taoyuan", "hsinchu", "miaoli", "yilan", "keelung",
    "taichung", "changhua", "nantou", "chiayi", "tainan", "kaohsiung", "pingtung",
    "hualien", "taitung", "penghu",
]


def _load_master():
    """マスターデータJSONを読み込む。"""
    import os
    master_path = os.path.join(os.path.dirname(__file__), "museums_master.json")
    try:
        with open(master_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"regions": {}, "categories": {}, "museums": []}


MEDIA_ORDER = ["painting", "print", "photo", "video", "sound", "sculpture",
               "installation", "design", "architecture", "documents"]
MEDIA_NAMES = {
    "zh": {"painting": "繪畫", "print": "版畫", "photo": "攝影", "video": "影像", "sound": "聲音",
           "sculpture": "雕塑・立體", "installation": "裝置", "design": "設計・工藝",
           "architecture": "建築", "documents": "文物・史料"},
    "ja": {"painting": "絵画", "print": "版画", "photo": "写真", "video": "映像", "sound": "サウンド",
           "sculpture": "立体・彫刻", "installation": "インスタレーション", "design": "デザイン・工芸",
           "architecture": "建築", "documents": "資料・文物"},
    "en": {"painting": "Painting", "print": "Print", "photo": "Photography", "video": "Video", "sound": "Sound",
           "sculpture": "Sculpture", "installation": "Installation", "design": "Design & Craft",
           "architecture": "Architecture", "documents": "Artifacts & Archives"},
}
MEDIA_UI = {
    "zh": {"toggle": "媒材", "note": "媒材不明的展覽，在篩選時不會顯示。"},
    "ja": {"toggle": "ジャンル", "note": "ジャンルが不明な展示は、絞り込み中は表示されません。"},
    "en": {"toggle": "Medium", "note": "Exhibitions with an unknown medium are hidden while filtering."},
}
_MEDIA_CACHE = {"mtime": None, "map": {}}


def _load_media_map():
    """exhibition_media.json -> {(museum, title_zh): [media ids]}. Missing/invalid file means no labels."""
    import os
    path = os.path.join(os.path.dirname(__file__), "exhibition_media.json")
    try:
        mtime = os.path.getmtime(path)
        if _MEDIA_CACHE["mtime"] == mtime:
            return _MEDIA_CACHE["map"]
        with open(path, "r", encoding="utf-8") as f:
            doc = json.load(f)
        mapping = {}
        for it in doc.get("items", []):
            ids = [m for m in it.get("media", []) if m in MEDIA_ORDER]
            if ids and it.get("museum") and it.get("title_zh"):
                mapping[(it["museum"], it["title_zh"])] = ids
        _MEDIA_CACHE["mtime"], _MEDIA_CACHE["map"] = mtime, mapping
        return mapping
    except Exception:
        return {}


def _get_localized(obj, lang):
    """多言語辞書から言語に応じた値を返す（英語フォールバック）。"""
    if isinstance(obj, dict):
        return obj.get(lang, obj.get("en", ""))
    return str(obj)


# SEO: canonical/hreflang. Self-referencing to the current request's own
# path (never a synthetic/positional-stable URL) -- uses the fixed SITE_URL
# (defined below) rather than request.host/scheme, since ProxyFix here only
# forwards client IP (x_for=1), not scheme/host, so request.url can resolve
# to the wrong scheme behind Render's proxy.
#
# Query-string policy (fixed 2026-12-05 per ChatGPT's independent review of
# PR #137): the *real* browser URL and GA4 keep every query param the
# visitor actually arrived with (utm_*, fbclid, gclid, ...) --
# this policy only governs the canonical/hreflang/og:url *values*, which
# must never vary by tracking params or every tracked click would look like
# its own "canonical" page to search engines. Only `lang` plus each route's
# own content-bearing params (currently just `q` on /search) survive here.
# `zh` is the default language everywhere (matches every per-route labels
# dict and sitemap.xml's existing parameter-free convention), so it is never
# written as an explicit `?lang=zh` -- `/` and `/?lang=zh` must canonicalize
# to the exact same single URL, not two different "canonical" URLs for the
# same content.
_HREFLANG_TAGS = {"zh": "zh-Hant", "en": "en", "ja": "ja"}
_VALID_LANGS = tuple(_HREFLANG_TAGS)
_DEFAULT_LANG = "zh"
_CONTENT_QUERY_PARAMS = {
    "search": {"q"},
}


def _canonical_lang():
    """The one normalization rule for `lang`, used everywhere: first value
    wins (Werkzeug's MultiDict.get already does this for a repeated param,
    e.g. `?lang=en&lang=ja` -> "en"), and any value outside the real set
    falls back to the default -- identical to what every route's own
    `lang = request.args.get("lang", "zh"); if lang not in X_LABELS: lang =
    "zh"` already does for rendering, so canonical/hreflang never disagree
    with what the page actually rendered."""
    lang = request.args.get("lang", _DEFAULT_LANG)
    return lang if lang in _VALID_LANGS else _DEFAULT_LANG


def _content_query_params():
    """Non-`lang` query params that this route's own content actually
    depends on, normalized by sorting so equivalent requests always produce
    a byte-identical URL regardless of the params' original order."""
    allowed = _CONTENT_QUERY_PARAMS.get(request.endpoint, frozenset())
    return dict(sorted((k, v) for k, v in request.args.items() if k in allowed))


def _seo_url(lang, content_params):
    """Shared URL-building policy for both canonical and hreflang -- they
    must never diverge, or a page's own canonical could point somewhere
    hreflang doesn't reciprocate, or vice versa."""
    params = dict(content_params)
    if lang != _DEFAULT_LANG:
        params["lang"] = lang
    qs = urlencode(sorted(params.items()))
    return SITE_URL + request.path + (f"?{qs}" if qs else "")


def _canonical_url():
    return _seo_url(_canonical_lang(), _content_query_params())


def _hreflang_links():
    """Reciprocal hreflang alternates for the current path: every variant's
    href is built the same way _canonical_url() would build it for a request
    to that variant, so each destination's hreflang entry always matches
    that destination's own canonical. x-default points at the zh variant,
    matching _DEFAULT_LANG."""
    content_params = _content_query_params()
    links = [(tag, _seo_url(code, content_params)) for code, tag in _HREFLANG_TAGS.items()]
    links.append(("x-default", _seo_url(_DEFAULT_LANG, content_params)))
    return links


def _offsite_label(ex, master, lang):
    """Explicit per-exhibition venue override text for list surfaces ('' when none)."""
    from scripts.venue_override import venue_override, override_text
    return override_text(venue_override(ex, master.get("regions")), lang)


def _home_spotlight(exhibitions, master, lang):
    """トップ用の注目枠: home_spotlight=true かつ fb_embed が有効な、会期が終わっていない展示を1件返す。"""
    from datetime import datetime, timezone, timedelta
    today = datetime.now(timezone(timedelta(hours=8))).date()
    for ex in exhibitions:
        if not ex.get("home_spotlight"):
            continue
        emb = _facebook_embed(ex.get("fb_embed"), compact=True)
        if not emb:
            continue
        normalized, start_dt, end_dt = _normalize_dates(ex.get("dates", ""))
        if end_dt and end_dt.date() < today:
            continue
        museum_id = ex.get("museum", "")
        museum_exs = [e for e in exhibitions if e.get("museum") == museum_id]
        try:
            idx = museum_exs.index(ex)
        except ValueError:
            continue
        museum_info = next((m for m in master.get("museums", []) if m.get("id") == museum_id), None)
        venue = _get_localized(museum_info.get("name", {}), lang) if museum_info else ""
        sep = "&" if "?" in exhibition_link(ex, lang, legacy_index=idx) else "?"
        return {
            "key": ex.get("title_zh", "") + "|" + museum_id,
            "title": _get_display_title(ex, lang),
            "dates": normalized,
            "venue": venue,
            "src": emb[0],
            "detail_url": exhibition_link(ex, lang, legacy_index=idx) + sep + "from=home_spotlight",
        }
    return None


@app.route("/")
def index():
    """メインページ: 地域・カテゴリでグループ化して展覧会一覧を表示する。"""
    lang = request.args.get("lang", "zh")
    if lang not in UI_LABELS:
        lang = "zh"

    master = _load_master()
    exhibitions = fetch_all_exhibitions()

    # 展覧会データをmuseum IDでインデックス化
    ex_by_museum = {}
    for ex in exhibitions:
        key = ex.get("museum", "")
        if key not in ex_by_museum:
            ex_by_museum[key] = []
        normalized, start_dt, end_dt = _normalize_dates(ex.get("dates", ""))
        # 展覧会のインデックス（詳細ページ用）
        museum_ex_idx = len([e for e in ex_by_museum.get(key, [])])
        next_event = None
        next_notice = None
        for evt in ex.get("events", []):
            try:
                from datetime import datetime
                evt_date = datetime.strptime(evt["date"], "%Y/%m/%d").date()
                from datetime import timezone, timedelta
                today_date = datetime.now(timezone(timedelta(hours=8))).date()
                if evt_date >= today_date:
                    days_until = (evt_date - today_date).days
                    evt_title = evt.get(f"title_{lang}", "") or evt.get("title_en", "") or evt.get("title_zh", "")
                    evt_note = evt.get(f"note_{lang}", "") or evt.get("note_en", "") or evt.get("note_zh", "")
                    if evt.get("type") == "notice":
                        if next_notice is None:
                            next_notice = {"date": evt["date"], "time": evt.get("time", ""), "title": evt_title, "note": evt_note, "days_until": days_until}
                    elif next_event is None:
                        next_event = {"date": evt["date"], "time": evt.get("time", ""), "title": evt_title, "days_until": days_until}
            except (ValueError, KeyError):
                pass
        stable_key = _stable_key(key, ex)
        recently_added = _recently_added(ex.get("added_at"))
        ex_by_museum[key].append({
            "title": _get_display_title(ex, lang),
            "stable_key": stable_key,
            "dates": normalized,
            "days_left": _calc_days_left(end_dt),
            "days_until_start": _calc_days_until_start(start_dt),
            "status": ex.get("status", "unknown"),
            "type": ex.get("type", ""),
            "location": ex.get("location", ""),
            "offsite_label": _offsite_label(ex, master, lang),
            "link": ex.get("link", ""),
            "detail_url": exhibition_link(ex, lang, legacy_index=museum_ex_idx),
            "artists": ex.get("artists", []),
            "curator": ex.get("curator", ""),
            "description": ex.get("description", ""),
            "excerpt": _truncate_excerpt(_get_description(ex, lang)),
            "next_event": next_event,
            "next_notice": next_notice,
            "recently_added": recently_added,
            "media": _load_media_map().get((key, ex.get("title_zh", "")), []),
        })

    # 地域ごとにグループ化
    regions_data = []
    for region_id in REGION_ORDER:
        region_museums = [
            m for m in master["museums"] if m["region"] == region_id
        ]

        if not region_museums:
            continue

        museum_entries = []
        for m in region_museums:
            mid = m["id"]
            exs = ex_by_museum.get(mid, [])
            # 開催中の展覧会を最初、近日開始を後ろにソート
            exs.sort(key=lambda e: (
                0 if e.get("status") == "current" else
                (1 if e.get("status") == "upcoming" else 2),
                e.get("days_until_start") or 0,
            ))
            is_closed_today = _is_closed_today(m.get("closed_day"), m.get("closed_days"), m.get("temp_closure_start"), m.get("temp_closure_end"), m.get("closed_monthly_weekday"), m.get("closed_monthly_nth", 1))
            has_current = any(e.get("status") == "current" or (
                e.get("status") == "unknown" and e.get("days_until_start") is None
            ) for e in exs)
            has_upcoming = any(e.get("status") == "upcoming" for e in exs)
            venue_events = []
            from datetime import datetime, timezone, timedelta
            today_date = datetime.now(timezone(timedelta(hours=8))).date()
            for evt in m.get("events", []):
                try:
                    evt_date = datetime.strptime(evt["date"], "%Y/%m/%d").date()
                    if evt_date >= today_date:
                        days_until = (evt_date - today_date).days
                        evt_title = evt.get(f"title_{lang}", "") or evt.get("title_en", "") or evt.get("title_zh", "")
                        evt_note = evt.get(f"note_{lang}", "") or evt.get("note_en", "") or evt.get("note_zh", "")
                        venue_events.append({
                            "date": evt["date"],
                            "time": evt.get("time", ""),
                            "title": evt_title,
                            "note": evt_note,
                            "type": evt.get("type", "event"),
                            "link": evt.get("link", ""),
                            "days_until": days_until,
                        })
                except (ValueError, KeyError):
                    pass

            museum_entries.append({
                "id": mid,
                "name": _get_localized(m["name"], lang),
                "hours": _get_localized(m.get("hours", {}), lang),
                "note": _get_localized(m.get("note", {}), lang),
                "address": _get_localized(m.get("address", {}), lang),
                "url": m.get("url", ""),
                "category": m.get("category", ""),
                "category_label": _get_localized(
                    master["categories"].get(m.get("category", ""), {}), lang
                ),
                "closed_today": is_closed_today,
                "has_schedule": m.get("closed_day") is not None or bool(m.get("closed_days")) or m.get("closed_monthly_weekday") is not None,
                "hours_uncertain": m.get("hours_uncertain", False),
                "has_current": has_current,
                "has_upcoming": has_upcoming,
                "lat": m.get("lat", 0),
                "lng": m.get("lng", 0),
                "exhibitions": exs,
                "venue_events": venue_events,
            })

        active_count = sum(1 for me in museum_entries if me["has_current"])
        upcoming_count = sum(1 for me in museum_entries if me["has_upcoming"])
        if not museum_entries:
            continue
        pinned_ids = {"honggah", "fotoaura"}
        museum_entries.sort(key=lambda me: (
            0 if me["id"] in pinned_ids else 1,
            0 if me["exhibitions"] else 1,
        ))
        regions_data.append({
            "id": region_id,
            "name": _get_localized(
                master["regions"].get(region_id, {}), lang
            ),
            "active_count": active_count,
            "museums": museum_entries,
        })

    closing_soon = []
    for mid, exs in ex_by_museum.items():
        museum_info = next((m for m in master["museums"] if m["id"] == mid), None)
        region_name = ""
        if museum_info:
            region_id = museum_info.get("region", "")
            region_name = _get_localized(master["regions"].get(region_id, {}), lang)
        for ex in exs:
            dl = ex.get("days_left")
            if dl is not None and 0 <= dl <= 7 and ex.get("status") != "upcoming":
                closing_soon.append({
                    "title": ex["title"],
                    "days_left": dl,
                    "museum": _get_localized(museum_info["name"], lang) if museum_info else mid,
                    "region": region_name,
                    "detail_url": ex["detail_url"],
                })
    closing_soon.sort(key=lambda x: x["days_left"])

    from datetime import datetime, timezone, timedelta
    today_str = datetime.now(timezone(timedelta(hours=8))).strftime("%Y/%m/%d")
    todays_events = []
    for region in regions_data:
        for museum in region["museums"]:
            for evt in museum.get("venue_events", []):
                if evt["date"] == today_str:
                    todays_events.append({
                        "time": evt["time"],
                        "title": evt["title"],
                        "museum": museum["name"],
                        "museum_id": museum["id"],
                        "region": region["name"],
                    })
            for ex in museum.get("exhibitions", []):
                ne = ex.get("next_event")
                if ne and ne.get("days_until") == 0:
                    todays_events.append({
                        "time": ne["time"],
                        "title": ne["title"],
                        "museum": museum["name"],
                        "museum_id": museum["id"],
                        "region": region["name"],
                    })

    labels = UI_LABELS[lang]
    region_names = {r_id: _get_localized(r_data, lang) for r_id, r_data in master.get("regions", {}).items()}
    region_names["other"] = "Other" if lang == "en" else ("その他" if lang == "ja" else "其他")

    # Museum name -> id mapping for localStorage key migration
    museum_name_to_id = {}
    for m in master["museums"]:
        for l in ("zh", "en", "ja"):
            n = m.get("name", {}).get(l, "")
            if n:
                museum_name_to_id[n] = m["id"]

    holiday_today = _get_holiday_today()
    last_updated = _get_last_updated()

    media_counts = {}
    for _exs in ex_by_museum.values():
        for _e in _exs:
            for _m in _e.get("media", []):
                media_counts[_m] = media_counts.get(_m, 0) + 1
    media_chips = [
        {"id": _m, "name": MEDIA_NAMES[lang][_m], "count": media_counts[_m]}
        for _m in MEDIA_ORDER if media_counts.get(_m)
    ]

    return render_template(
        "index.html",
        labels=labels,
        media_chips=media_chips,
        media_ui=MEDIA_UI[lang],
        regions=regions_data,
        closing_soon=closing_soon,
        todays_events=todays_events,
        current_lang=lang,
        region_names_json=json.dumps(region_names, ensure_ascii=False),
        region_alias_json=json.dumps({_n: _rid for _rid, _rd in master.get("regions", {}).items() for _n in set(v for v in _rd.values() if isinstance(v, str) and v)}, ensure_ascii=False),
        museum_name_to_id_json=json.dumps(museum_name_to_id, ensure_ascii=False),
        holiday_today=holiday_today,
        last_updated=last_updated,
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
        spotlight=_home_spotlight(exhibitions, master, lang),
    )


TAIWAN_HOLIDAYS_2026 = {
    "2026-01-01": "元旦",
    "2026-02-15": "小年夜", "2026-02-16": "除夕", "2026-02-17": "春節", "2026-02-18": "春節",
    "2026-02-19": "春節", "2026-02-20": "春節(補假)",
    "2026-02-27": "和平紀念日(補假)", "2026-02-28": "和平紀念日",
    "2026-04-03": "兒童節(補假)", "2026-04-04": "兒童節",
    "2026-04-05": "清明節", "2026-04-06": "清明節(補假)",
    "2026-05-01": "勞動節",
    "2026-06-19": "端午節",
    "2026-09-25": "中秋節", "2026-09-28": "教師節",
    "2026-10-09": "國慶日(補假)", "2026-10-10": "國慶日",
    "2026-10-25": "臺灣光復紀念日", "2026-10-26": "臺灣光復紀念日(補假)",
    "2026-12-25": "行憲紀念日",
    "2026-12-31": "跨年",
}


# Government calendar: DGPA annual CSV, dataset 14718.
# Date coverage verified in Actions run 46227060318.
# Ordinary weekends are not included. Government holidays do not prove venue opening.
TAIWAN_HOLIDAYS_2027 = {
    "2027-01-01": "元旦",
    "2027-02-04": "除夕前一日",
    "2027-02-05": "除夕",
    "2027-02-06": "春節",
    "2027-02-07": "春節",
    "2027-02-08": "春節",
    "2027-02-09": "春節(補假)",
    "2027-02-10": "春節(補假)",
    "2027-02-28": "和平紀念日",
    "2027-03-01": "和平紀念日(補假)",
    "2027-04-04": "兒童節",
    "2027-04-05": "清明節",
    "2027-04-06": "兒童節(補假)",
    "2027-04-30": "勞動節(補假)",
    "2027-05-01": "勞動節",
    "2027-06-09": "端午節",
    "2027-09-15": "中秋節",
    "2027-09-28": "教師節",
    "2027-10-10": "國慶日",
    "2027-10-11": "國慶日(補假)",
    "2027-10-25": "臺灣光復紀念日",
    "2027-12-24": "行憲紀念日(補假)",
    "2027-12-25": "行憲紀念日",
    "2027-12-31": "元旦(補假)",
}

TAIWAN_HOLIDAYS_BY_YEAR = {
    2026: TAIWAN_HOLIDAYS_2026,
    2027: TAIWAN_HOLIDAYS_2027,
}


def _holiday_for_date(day):
    """Return a holiday label; None does not establish venue opening."""
    return TAIWAN_HOLIDAYS_BY_YEAR.get(day.year, {}).get(day.isoformat())


def _get_holiday_today():
    """本日が台湾の祝祭日かどうか判定し、祝日名を返す。Noneなら平日。"""
    from datetime import datetime, timezone, timedelta
    tw_tz = timezone(timedelta(hours=8))
    return _holiday_for_date(datetime.now(tw_tz).date())


def _get_last_updated():
    """サイトの最終更新表示用。exhibition_details.jsonのfetched_at(description充実化)と
    manual_exhibitions.jsonのadded_at(新規展示追加)、両方の最新日付を比較して新しい方を返す。
    片方だけ見ると「新規展示を追加したのにdescriptionスクレイプはしていない」ケースで
    表示が古いまま止まって見える(2026-08-06に発覚)ため両方見る。"""
    candidates = []

    details_path = os.path.join(os.path.dirname(__file__), "exhibition_details.json")
    try:
        with open(details_path, "r", encoding="utf-8") as f:
            details = json.load(f)
        candidates += [v.get("fetched_at") for v in details.values() if v.get("fetched_at")]
    except Exception:
        pass

    manual_path = os.path.join(os.path.dirname(__file__), "manual_exhibitions.json")
    try:
        with open(manual_path, "r", encoding="utf-8") as f:
            manual = json.load(f)
        candidates += [e.get("added_at") for e in manual.get("exhibitions", []) if e.get("added_at")]
    except Exception:
        pass

    return latest_update_date(candidates)


def _is_closed_today(closed_day, closed_days=None, temp_closure_start=None, temp_closure_end=None, closed_monthly_weekday=None, closed_monthly_nth=1):
    """本日が休館日かどうか判定する（0=月曜, 6=日曜）。台湾時間(UTC+8)基準。
    祝祭日の場合はFalseを返す（祝日は別途注意喚起するため）。
    temp_closure_start/end（"YYYY-MM-DD"）が指定されていれば、その期間中は常にTrue（夏季休館等）。
    closed_monthly_weekday/closed_monthly_nthが指定されていれば「毎月第N〜曜日」休館として判定する
    （例: fuzhong15の「毎月第1月曜」はclosed_monthly_weekday=0, closed_monthly_nth=1）。
    この場合、通常の曜日ベースclosed_day/closed_daysより優先される。"""
    from datetime import datetime, timezone, timedelta
    tw_tz = timezone(timedelta(hours=8))
    today = datetime.now(tw_tz).date()
    today_str = today.isoformat()
    if temp_closure_start and temp_closure_end and temp_closure_start <= today_str <= temp_closure_end:
        return True
    # 祝祭日は曜日休館判定をスキップ（施設により対応が異なるため）
    if _holiday_for_date(today) is not None:
        return False
    today_weekday = today.weekday()
    if closed_monthly_weekday is not None:
        if today_weekday != closed_monthly_weekday:
            return False
        nth = (today.day - 1) // 7 + 1
        return nth == closed_monthly_nth
    if closed_days:
        return today_weekday in closed_days
    if closed_day is not None:
        return today_weekday == closed_day
    return False


@app.route("/taishin")
def taishin():
    """台新藝術獎アーカイブページ。"""
    lang = request.args.get("lang", "zh")
    if lang not in TAISHIN_LABELS:
        lang = "zh"

    taishin_path = os.path.join(os.path.dirname(__file__), "taishin_award.json")
    try:
        with open(taishin_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        editions = list(reversed(data.get("editions", [])))
    except Exception:
        editions = []

    return render_template(
        "taishin.html",
        labels=TAISHIN_LABELS[lang],
        editions=editions,
        current_lang=lang,
        category_map=TAISHIN_CATEGORY_LABELS.get(lang, {}),
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
    )


TAISHIN_CATEGORY_LABELS = {
    "ja": {
        "視覺藝術獎": "視覚芸術賞",
        "視覺藝術": "視覚芸術",
        "表演藝術獎": "表演芸術賞",
        "表演藝術": "表演芸術",
        "年度大獎": "年度大賞",
        "年度入選獎": "年度入選",
        "評審團特別獎": "審査員特別賞",
    },
    "en": {
        "視覺藝術獎": "Visual Arts Award",
        "視覺藝術": "Visual Arts",
        "表演藝術獎": "Performing Arts Award",
        "表演藝術": "Performing Arts",
        "年度大獎": "Grand Prize",
        "年度入選獎": "Annual Selection",
        "評審團特別獎": "Jury Special Prize",
    },
    "zh": {},
}


TAISHIN_LABELS = {
    "en": {
        "title": "Taishin Arts Award — Winners & Finalists Archive",
        "subtitle": "Complete archive of Taiwan's most prestigious contemporary art award (2002–present)",
        "intro": "The Taishin Arts Award, established in 2002 by the Taishin Bank Foundation for Arts and Culture, is Taiwan's most important contemporary art prize. It recognizes outstanding works in visual arts and performing arts, with an annual Grand Prize of NT$1.5 million. This page archives all winners and finalists since the award's inception.",
        "winners": "Winners",
        "finalists": "Finalists",
        "articles": "Related Articles",
        "back": "Exhibitions",
    },
    "ja": {
        "title": "台新芸術賞 — 受賞者・ファイナリスト一覧",
        "subtitle": "台湾最高峰の現代芸術賞・全記録（2002年〜現在）",
        "intro": "台新芸術賞（Taishin Arts Award）は、台新銀行文化芸術基金会が2002年に創設した台湾最重要の現代芸術賞です。視覚芸術と舞台芸術の優れた作品を表彰し、年度大賞の賞金はNT$150万（約700万円）。このページでは創設以来の全受賞者とファイナリストを一覧できます。",
        "winners": "受賞者",
        "finalists": "ファイナリスト",
        "articles": "関連記事",
        "back": "展覧会情報",
    },
    "zh": {
        "title": "台新藝術獎 — 歷屆得獎者與入圍名單",
        "subtitle": "台灣最重要當代藝術獎項完整紀錄（2002年至今）",
        "intro": "台新藝術獎由台新銀行文化藝術基金會於2002年創立，是台灣最具指標性的當代藝術獎項。表彰視覺藝術與表演藝術領域的傑出作品，年度大獎獎金為新台幣150萬元。本頁彙整自創獎以來所有得獎者與入圍作品。",
        "winners": "得獎者",
        "finalists": "入圍",
        "articles": "相關報導",
        "back": "展覽資訊",
    },
}


DISCOVER_LABELS = {
    "en": {
        "title": "Discover — Taiwan Art Now",
        "heading": "Discover",
        "subtitle": "Swipe through exhibition descriptions and find what speaks to you",
        "back": "Exhibitions",
        "like": "Want to go",
        "seen": "Already seen",
        "skip": "Skip",
        "undo": "Undo",
        "empty": "You've seen every exhibition currently listed.",
        "empty_sub": "Come back after new exhibitions are added.",
        "restart": "Start over",
        "empty_skipped": "You've gone through everything else. {n} skipped exhibitions are hidden for 14 days; \"Start over\" shows them again.",
        "days_left": "days left",
        "today_last": "last day",
        "view_details": "Tap for full details →",
        "count_left": "left",
        "tutorial_title": "How to browse",
        "tutorial_like": "Swipe right to mark “Want to go”",
        "tutorial_seen": "Not sure yet? Swipe left to skip for now",
        "tutorial_tap": "Tap the card for full details, or tap “Already seen” once you have",
        "tutorial_got_it": "Got it, let's go",
        "scroll_more": "scroll for more",
    },
    "ja": {
        "title": "発見 — Taiwan Art Now",
        "heading": "発見",
        "subtitle": "展覧会の概要をスワイプして、気になる一つと出会う",
        "back": "展覧会情報",
        "like": "行きたい",
        "seen": "観た",
        "skip": "スキップ",
        "undo": "戻す",
        "empty": "現在掲載中の展覧会はすべて見終わりました。",
        "empty_sub": "新しい展覧会が追加されたら、また見に来てください。",
        "restart": "最初から見る",
        "empty_skipped": "ほかはすべて見終わりました。スキップした{n}件は14日間非表示です。「最初から見る」で再表示します。",
        "days_left": "日で終了",
        "today_last": "本日最終日",
        "view_details": "タップで詳細を見る →",
        "count_left": "件残り",
        "tutorial_title": "使い方",
        "tutorial_like": "右にスワイプすると「行きたい」に登録",
        "tutorial_seen": "まだ決められない？左にスワイプで一旦スキップ",
        "tutorial_tap": "タップで詳細を表示。観た後は「観た」ボタンで記録",
        "tutorial_got_it": "わかった、見てみる",
        "scroll_more": "スクロールで続きを読む",
    },
    "zh": {
        "title": "發現 — Taiwan Art Now",
        "heading": "發現",
        "subtitle": "滑動瀏覽展覽簡介，遇見讓你心動的那一檔",
        "back": "展覽資訊",
        "like": "想去",
        "seen": "已看過",
        "skip": "略過",
        "undo": "復原",
        "empty": "目前刊載的展覽都看過了。",
        "empty_sub": "有新展覽上架時再回來看看吧。",
        "restart": "重新開始",
        "empty_skipped": "其他展覽都看過了。略過的 {n} 檔展覽會隱藏 14 天，按「重新開始」可再次顯示。",
        "days_left": "天結束",
        "today_last": "今天最後一天",
        "view_details": "點擊查看詳情 →",
        "count_left": "則",
        "tutorial_title": "使用方式",
        "tutorial_like": "向右滑動可標記「想去」",
        "tutorial_seen": "還沒決定？向左滑動先略過",
        "tutorial_tap": "點擊卡片查看詳情，看過後可按「已看過」",
        "tutorial_got_it": "了解，開始瀏覽",
        "scroll_more": "下滑閱讀更多",
    },
}


def _mix_ending_soon(cards, rng=None, window=8, limit=3, days=7):
    """シャッフル済みの cards の先頭付近に、終了間近(残り days 日以内)の展示を
    最大 limit 件だけ混ぜる。それ以外の並びは変えない（セレンディピティ原則を保つ）。"""
    import random as _random
    rng = rng or _random
    soon = [c for c in cards if c.get("days_left") is not None and c["days_left"] <= days][:limit]
    if not soon:
        return cards
    ids = {id(c) for c in soon}
    rest = [c for c in cards if id(c) not in ids]
    head = rest[: max(window - len(soon), 0)]
    tail = rest[len(head):]
    for c in soon:
        head.insert(rng.randint(0, len(head)), c)
    cards[:] = head + tail
    return cards


_SHARE_LABELS = {
    "zh": {"title": "朋友分享的想去展覽", "note": "任何拿到這個網址的人都能看到這份清單。這裡只顯示想去的展覽。",
           "empty": "找不到這些展覽（可能已下架）", "cta": "看更多展覽", "ended": "已結束",
           "days_left": lambda d: "最後一天" if d == 0 else "剩%d天" % d},
    "ja": {"title": "友だちが共有した「行きたい」展示", "note": "このURLを知っている人は誰でもこのリストを見られます。表示するのは「行きたい」展示のみです。",
           "empty": "該当する展示が見つかりません（掲載が終了した可能性があります）", "cta": "もっと展示を見る", "ended": "会期終了",
           "days_left": lambda d: "最終日" if d == 0 else "残り%d日" % d},
    "en": {"title": "Exhibitions a friend wants to see", "note": "Anyone with this URL can view this list. Only 'want to go' exhibitions are shown.",
           "empty": "These exhibitions could not be found (they may have been removed).", "cta": "Browse more exhibitions", "ended": "Ended",
           "days_left": lambda d: "Last day" if d == 0 else "%dd left" % d},
}
_SHARE_MAX_KEYS = 60


def _share_hash(normalized_key):
    """FNV-1a 32bit over UTF-16 code units, base36. Must match _mlShareHash in index.html."""
    h = 0x811C9DC5
    data = normalized_key.encode("utf-16-le")
    for i in range(0, len(data), 2):
        h ^= data[i] | (data[i + 1] << 8)
        h = (h * 0x01000193) & 0xFFFFFFFF
    digits = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while True:
        out = digits[h % 36] + out
        h //= 36
        if h == 0:
            return out


@app.route("/shared-list")
def shared_list():
    """Read-only, stateless, noindex view of a shared 'want to go' list.
    The URL carries only short hashes of public exhibition keys; nothing is stored."""
    import re as _re
    lang = request.args.get("lang", "zh")
    if lang not in _SHARE_LABELS:
        lang = "zh"
    wanted = []
    for tok in (request.args.get("k", "") or "")[:1200].split(","):
        tok = tok.strip().lower()
        if _re.fullmatch(r"[0-9a-z]{1,8}", tok) and tok not in wanted:
            wanted.append(tok)
        if len(wanted) >= _SHARE_MAX_KEYS:
            break
    master = _load_master()
    museum_by_id = {m["id"]: m for m in master["museums"]}
    items = []
    if wanted:
        wanted_set = set(wanted)
        idx_by_museum = {}
        for ex in fetch_all_exhibitions():
            mid = ex.get("museum", "")
            idx = idx_by_museum.get(mid, 0)
            idx_by_museum[mid] = idx + 1
            norm = _re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff\u3400-\u4dbf]", "_", _stable_key(mid, ex))
            if _share_hash(norm) not in wanted_set:
                continue
            _, _, end_dt = _normalize_dates(ex.get("dates", ""))
            m = museum_by_id.get(mid, {})
            items.append({
                "title": _get_display_title(ex, lang),
                "museum": _get_localized(m.get("name", {}), lang) or mid,
                "dates": _normalize_dates(ex.get("dates", ""))[0],
                "days_left": _calc_days_left(end_dt),
                "detail_url": exhibition_link(ex, lang, legacy_index=idx),
            })
        items.sort(key=lambda i: (i["days_left"] is None or i["days_left"] < 0, i["days_left"] if i["days_left"] is not None else 10**6))
    resp = make_response(render_template("shared_list.html", labels=_SHARE_LABELS[lang], items=items, current_lang=lang))
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/discover")
def discover():
    """展覧会概要をカード形式でスワイプ発見できるページ。画像は使わずテキストの
    読みやすさを最優先にする（2026-08-27、ユーザー要望による新規ページ）。
    「セレンディピティ原則」を守るため、対象は常に全展覧会（フィルタなし）、
    表示順は毎回シャッフルして特定施設に偏らないようにする。"""
    lang = request.args.get("lang", "zh")
    if lang not in DISCOVER_LABELS:
        lang = "zh"

    master = _load_master()
    museum_by_id = {m["id"]: m for m in master["museums"]}
    exhibitions = fetch_all_exhibitions()

    idx_by_museum = {}
    cards = []
    for ex in exhibitions:
        mid = ex.get("museum", "")
        idx = idx_by_museum.get(mid, 0)
        idx_by_museum[mid] = idx + 1

        if ex.get("type") == "performance":
            continue  # 関連イベントの有無ではなく、展示種別で判定する

        desc = _get_description(ex, lang)
        excerpt = (desc or "").strip()
        if not excerpt:
            continue  # 読ませる概要がないカードは対象外

        _, _, end_dt = _normalize_dates(ex.get("dates", ""))
        m = museum_by_id.get(mid, {})
        from scripts.venue_override import venue_override, override_name
        _ov = venue_override(ex, master["regions"])
        region_id = m.get("region", "other")
        if _ov:
            # explicit override: never show the owning venue's region for a show held elsewhere
            region_id = _ov["region"] or ""
        region_name = (_get_localized(master["regions"].get(region_id, {}), lang) or region_id) if region_id else ""

        artists = ex.get("artists", [])
        artists_label = "、".join(artists[:3]) if lang == "zh" else ", ".join(artists[:3])
        if len(artists) > 3:
            artists_label += "…"

        cards.append({
            "title": _get_display_title(ex, lang),
            "museum": (override_name(_ov, lang) if _ov else "") or _get_localized(m.get("name", {}), lang) or mid,
            "region": region_name,
            "dates": _normalize_dates(ex.get("dates", ""))[0],
            "days_left": _calc_days_left(end_dt),
            "artists": artists_label,
            "excerpt": excerpt,
            "stable_key": _stable_key(mid, ex),
            "detail_url": exhibition_link(ex, lang, legacy_index=idx),
        })

    import random
    random.shuffle(cards)
    _mix_ending_soon(cards)

    return render_template(
        "discover.html",
        labels=DISCOVER_LABELS[lang],
        cards=cards,
        current_lang=lang,
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
    )


_PLAN_LABELS = {
    "zh": {"pick": "選擇地區", "pick_note": "請先選擇地區，再查看行程。", "count": "{n} 處", "title": "行程規劃", "lead": "選擇日期與地區，列出每天可以看的展覽（已排除休館日與會期外）。",
           "from": "開始", "to": "結束", "region": "地區", "all": "全部地區", "go": "查看行程",
           "closed": "休館：", "none": "這天沒有符合的展覽", "holiday": "國定假日（開館時間請再確認）",
           "ends": "至 {d}", "oneday": "僅此日", "max": "最多 14 天", "back": "回首頁"},
    "ja": {"pick": "地域を選ぶ", "pick_note": "地域を選ぶと、日ごとのプランが表示されます。", "count": "{n}会場", "title": "旅程プランナー", "lead": "日付と地域を選ぶと、日ごとに観られる展示を並べます（休館日・会期外は除外）。",
           "from": "開始日", "to": "終了日", "region": "地域", "all": "すべての地域", "go": "プランを見る",
           "closed": "休館：", "none": "この日に観られる展示はありません", "holiday": "祝日（開館時間は要確認）",
           "ends": "〜{d}", "oneday": "この日のみ", "max": "最大14日間", "back": "ホームへ"},
    "en": {"pick": "Choose a region", "pick_note": "Choose a region to see the day-by-day plan.", "count": "{n} venues", "title": "Trip planner", "lead": "Pick dates and a region to see what you can visit each day (closed days and out-of-run shows are left out).",
           "from": "From", "to": "To", "region": "Region", "all": "All regions", "go": "Show plan",
           "closed": "Closed: ", "none": "Nothing to see on this day", "holiday": "Public holiday (check opening hours)",
           "ends": "until {d}", "oneday": "this day only", "max": "up to 14 days", "back": "Home"},
}


@app.route("/plan")
def trip_plan_page():
    """旅程プランナー: 期間と地域から、日ごとに観られる展示を並べる（保存なし・GETのみ）。"""
    from datetime import datetime, timezone, timedelta, date as _date
    import trip_plan
    lang = request.args.get("lang", "zh")
    if lang not in _PLAN_LABELS:
        lang = "zh"
    master = _load_master()
    venues = {m["id"]: m for m in master["museums"]}
    today = datetime.now(timezone(timedelta(hours=8))).date()

    def _d(name, default):
        try:
            return _date.fromisoformat(request.args.get(name, ""))
        except ValueError:
            return default
    first = _d("from", today)
    last = _d("to", first + timedelta(days=2))
    if last < first:
        last = first
    region = request.args.get("region", "")
    if region and region not in master.get("regions", {}):
        region = ""

    items = []
    idx_by_museum = {}
    for ex in fetch_all_exhibitions():
        mid = ex.get("museum", "")
        idx = idx_by_museum.get(mid, 0)
        idx_by_museum[mid] = idx + 1
        m = venues.get(mid)
        if not m or (region and m.get("region") != region):
            continue
        _, s_dt, e_dt = _normalize_dates(ex.get("dates", ""))
        items.append({
            "museum": mid,
            "title": _get_display_title(ex, lang),
            "start": s_dt.date() if s_dt else None,
            "end": e_dt.date() if e_dt else None,
            "url": exhibition_link(ex, lang, legacy_index=idx),
        })
    days = trip_plan.build_plan(items, venues, first, last, _holiday_for_date) if region else []
    names = {mid: (_get_localized(v.get("name", {}), lang) or mid) for mid, v in venues.items()}
    regions = [(rid, _get_localized(rd, lang) or rid) for rid, rd in master.get("regions", {}).items()]
    return render_template("plan.html", labels=_PLAN_LABELS[lang], days=days, names=names,
                           regions=regions, region=region, first=first, last=last,
                           current_lang=lang, canonical_url=_canonical_url())


@app.route("/featured")
def featured():
    """台新賞受賞アーティストの動向ページ。"""
    lang = request.args.get("lang", "zh")
    if lang not in FEATURED_LABELS:
        lang = "zh"

    activities_path = os.path.join(os.path.dirname(__file__), "artist_activities.json")
    taishin_path = os.path.join(os.path.dirname(__file__), "taishin_award.json")

    artists_data = []
    try:
        with open(activities_path, "r", encoding="utf-8") as f:
            activities = json.load(f).get("artists", {})
        with open(taishin_path, "r", encoding="utf-8") as f:
            taishin = json.load(f)

        # 対象: 直近10年の視覚芸術賞+年度大賞
        target_cats = ["視覺藝術獎", "年度大獎"]
        for ed in reversed(taishin.get("editions", [])):
            if ed["edition"] < 15:
                break
            for w in ed.get("winners", []):
                if w.get("category_zh") not in target_cats:
                    continue
                en = w.get("artist_en", "")
                zh = w.get("artist_zh", "")
                if not en:
                    continue
                # 表演芸術系を除外（視覚芸術フォーカス）
                performing_keywords = ["劇團", "舞團", "劇場", "Theatre", "Dance", "Troupe"]
                if any(kw in zh or kw in en for kw in performing_keywords):
                    continue
                activity = activities.get(en, {})
                artists_data.append({
                    "artist_en": en,
                    "artist_zh": zh,
                    "edition": ed["edition"],
                    "category": w.get("category_zh", ""),
                    "articles": sorted(
                        activity.get("articles", []),
                        key=lambda a: a.get("date", ""), reverse=True,
                    ),
                    "current_exhibitions": activity.get("current_exhibitions", []),
                })
    except Exception:
        pass

    return render_template(
        "featured.html",
        labels=FEATURED_LABELS[lang],
        artists=artists_data,
        current_lang=lang,
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
    )


FEATURED_LABELS = {
    "en": {
        "title": "Featured Artists — Taiwan Art Now",
        "subtitle": "Recent activities of Taishin Arts Award visual arts winners",
        "intro": "Tracking the latest exhibitions and activities of Taishin Arts Award winners in visual arts and grand prize categories (2016–present). Articles sourced from ARTouch and other media.",
        "back": "Exhibitions",
        "no_articles": "No recent articles found.",
        "current_shows": "Current Exhibitions",
        "international": "International",
        "recent_press": "Recent Press",
    },
    "ja": {
        "title": "注目アーティスト — Taiwan Art Now",
        "subtitle": "台新芸術賞 視覚芸術賞受賞者の最新動向",
        "intro": "台新芸術賞の視覚芸術賞・年度大賞の受賞者（2016年以降）の最新展示活動を追跡しています。記事はARTouch等のメディアから収集。",
        "back": "展覧会情報",
        "no_articles": "最近の記事が見つかりません。",
        "current_shows": "現在の展示",
        "international": "国際的な活動",
        "recent_press": "最近の記事",
    },
    "zh": {
        "title": "焦點藝術家 — Taiwan Art Now",
        "subtitle": "台新藝術獎視覺藝術得主近期動態",
        "intro": "追蹤台新藝術獎視覺藝術獎與年度大獎得主（2016年至今）的最新展覽活動。報導來源為典藏ARTouch等藝術媒體。",
        "back": "展覽資訊",
        "no_articles": "暫無近期報導。",
        "current_shows": "現正展出",
        "international": "國際動態",
        "recent_press": "近期報導",
    },
}


@app.route("/archive")
def archive():
    """過去（終了済み）展覧会アーカイブ。"""
    from scraper import load_archive
    lang = request.args.get("lang", "zh")
    if lang not in ARCHIVE_LABELS:
        lang = "zh"
    master = _load_master()
    museum_names = {m["id"]: _get_localized(m["name"], lang) for m in master["museums"]}
    items = []
    for ex in load_archive():
        items.append({
            "title": _get_display_title(ex, lang),
            "museum_name": museum_names.get(ex.get("museum", ""), ex.get("museum", "")),
            "dates": ex.get("dates", ""),
            "link": ex.get("link", ""),
            "artists": ex.get("artists", []),
        })
    items.sort(key=lambda x: x["dates"], reverse=True)
    return render_template(
        "archive.html",
        labels=ARCHIVE_LABELS[lang],
        items=items,
        current_lang=lang,
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
    )


ARCHIVE_LABELS = {
    "en": {
        "title": "Archive — Taiwan Art Now",
        "subtitle": "Past exhibitions in Taiwan",
        "back": "Exhibitions",
        "no_data": "No archived exhibitions yet.",
    },
    "ja": {
        "title": "アーカイブ — Taiwan Art Now",
        "subtitle": "台湾の過去の展覧会",
        "back": "展覧会情報",
        "no_data": "まだアーカイブはありません。",
    },
    "zh": {
        "title": "歷年展覽 — Taiwan Art Now",
        "subtitle": "台灣過去的展覽",
        "back": "展覽資訊",
        "no_data": "暫無歷年展覽資料。",
    },
}


# These five routes predate the session-authenticated /api/private-subscribers/*
# API and originally trusted a client-supplied sender_id/ref with no ownership
# check at all -- anyone who knew (or guessed) another subscriber's ref/sender_id
# could sync, unsubscribe, or change their settings. subscriber-bridge.js still
# falls back to them whenever the private API returns a non-OK response, so
# they could not simply be deleted without that fallback starting to 404
# instead of degrading gracefully. protected_subscriber_route (already written
# and unit-tested, previously never wired in -- see private_subscriber_route_guard.py)
# closes the hole by requiring the same session cookie used by the private API
# and rejecting any ref-based request outright, while leaving the endpoints
# themselves in place so cached/pre-migration clients fail closed instead of 404.
from private_subscriber_route_guard import protected_subscriber_route


@app.route("/api/subscribers/sync", methods=["POST"])
@protected_subscriber_route("/api/subscribers/sync")
def api_sync_favs():
    """Sync user favs/visited from client to server (tied to Messenger sender_id or ref)."""
    data = request.get_json(silent=True) or {}
    sender_id = data.get("sender_id", "")
    ref_code = data.get("ref", "")
    favs = data.get("favs", {})
    visited = data.get("visited", {})
    subs = _load_subscribers()
    # Resolve sender_id from ref if not provided directly
    if not sender_id and ref_code:
        sender_id = subs.get("refs", {}).get(ref_code, "")
    if not sender_id:
        return {"error": "sender_id or valid ref required"}, 400
    if sender_id not in subs["users"]:
        return {"error": "not subscribed"}, 404
    subs["users"][sender_id]["favs"] = favs
    subs["users"][sender_id]["visited"] = visited
    _save_subscribers(subs)
    return {"status": "synced"}


@app.route("/api/subscribers/link-ref", methods=["POST"])
@protected_subscriber_route("/api/subscribers/link-ref")
def api_link_ref():
    """Link a ref code to an existing subscriber (for manual pairing)."""
    data = request.get_json(silent=True) or {}
    ref_code = data.get("ref", "")
    sender_id = data.get("sender_id", "")
    if not ref_code or not sender_id:
        return {"error": "ref and sender_id required"}, 400
    subs = _load_subscribers()
    if sender_id not in subs["users"]:
        return {"error": "sender_id not subscribed"}, 404
    if "refs" not in subs:
        subs["refs"] = {}
    subs["refs"][ref_code] = sender_id
    subs["users"][sender_id]["ref"] = ref_code
    _save_subscribers(subs)
    return {"status": "linked"}


@app.route("/api/subscribers/status")
@protected_subscriber_route("/api/subscribers/status")
def api_subscriber_status():
    """Check subscription status by sender_id or ref code."""
    sender_id = request.args.get("sender_id", "")
    ref_code = request.args.get("ref", "")
    subs = _load_subscribers()
    if ref_code:
        sid = subs.get("refs", {}).get(ref_code)
        if sid and sid in subs["users"]:
            user = subs["users"][sid]
            return {"subscribed": True, "weekly_digest": user.get("weekly_digest", True), "fav_alerts": user.get("fav_alerts", True)}
        return {"subscribed": False}
    if sender_id:
        user = subs["users"].get(sender_id)
        if user:
            return {"subscribed": True, "weekly_digest": user.get("weekly_digest", True), "fav_alerts": user.get("fav_alerts", True)}
    return {"subscribed": False}


@app.route("/api/subscribers/unsubscribe", methods=["POST"])
@protected_subscriber_route("/api/subscribers/unsubscribe")
def api_unsubscribe():
    """Unsubscribe via ref code (called from site UI)."""
    data = request.get_json(silent=True) or {}
    ref_code = data.get("ref", "")
    if not ref_code:
        return {"error": "ref required"}, 400
    subs = _load_subscribers()
    sender_id = subs.get("refs", {}).get(ref_code)
    if sender_id and sender_id in subs["users"]:
        del subs["users"][sender_id]
        if ref_code in subs.get("refs", {}):
            del subs["refs"][ref_code]
        _save_subscribers(subs)
        return {"status": "unsubscribed"}
    return {"error": "not found"}, 404


@app.route("/api/subscribers/settings", methods=["POST"])
@protected_subscriber_route("/api/subscribers/settings")
def api_subscriber_settings():
    """Update notification settings for a subscriber."""
    data = request.get_json(silent=True) or {}
    sender_id = data.get("sender_id", "")
    if not sender_id:
        return {"error": "sender_id required"}, 400
    subs = _load_subscribers()
    if sender_id not in subs["users"]:
        return {"error": "not subscribed"}, 404
    if "weekly_digest" in data:
        subs["users"][sender_id]["weekly_digest"] = bool(data["weekly_digest"])
    if "fav_alerts" in data:
        subs["users"][sender_id]["fav_alerts"] = bool(data["fav_alerts"])
    _save_subscribers(subs)
    return {"status": "updated"}


@app.route("/api/push/vapid-public-key")
def api_push_vapid_public_key():
    return {"key": VAPID_PUBLIC_KEY}


@app.route("/api/push/subscribe", methods=["POST"])
def api_push_subscribe():
    """Store a browser's Push subscription (called after Notification
    permission is granted). Keyed by endpoint, which is unique per
    browser+device+origin, so re-subscribing just overwrites in place --
    but only the browser holding the owner_token issued on first subscribe
    may do that overwrite; a bare endpoint string is not proof of ownership
    (see subscriber_mutations.verify_push_owner). A fresh subscription mints
    a new owner_token and returns it; the browser must store it and send it
    back on every future subscribe/unsubscribe/sync-favs call for this
    endpoint."""
    import secrets
    import private_subscriber_store
    from subscriber_mutations import push_token_digest, subscribe_push, verify_push_owner

    data = request.get_json(silent=True) or {}
    endpoint = data.get("endpoint", "")
    keys = data.get("keys", {})
    provided_token = data.get("owner_token", "")
    if not endpoint or not isinstance(keys, dict) or not keys.get("p256dh") or not keys.get("auth"):
        return {"error": "invalid subscription"}, 400

    def mutate(state):
        existing = state["subscriptions"].get(endpoint)
        if existing is not None and existing.get("owner_token_hash"):
            if not verify_push_owner(state, endpoint, provided_token):
                return "forbidden"
            owner_token, owner_token_hash = provided_token, existing["owner_token_hash"]
        else:
            # No existing record, or a pre-migration legacy record with no
            # owner_token_hash yet (see docs/security/ADAPTER_README.md):
            # the only way to reach this endpoint at all is to be the
            # browser pushManager.getSubscription() returns it to, so
            # claiming an unclaimed legacy record this way is no weaker
            # than the pre-cutover behavior, and self-heals it going
            # forward. Once claimed, only a matching owner_token can update it.
            owner_token = secrets.token_urlsafe(32)
            owner_token_hash = push_token_digest(owner_token)
        subscribe_push(state, endpoint, keys, owner_token_hash)
        return owner_token

    try:
        outcome = private_subscriber_store.mutate_push(mutate)
    except ValueError:
        return {"error": "invalid_request"}, 400
    except Exception:
        app.logger.warning("Push subscribe unavailable")
        return {"error": "unavailable"}, 503
    if outcome == "forbidden":
        return {"error": "forbidden"}, 403
    return {"status": "subscribed", "owner_token": outcome}


@app.route("/api/push/unsubscribe", methods=["POST"])
def api_push_unsubscribe():
    import private_subscriber_store
    from subscriber_mutations import verify_push_owner

    data = request.get_json(silent=True) or {}
    endpoint = data.get("endpoint", "")
    provided_token = data.get("owner_token", "")

    def mutate(state):
        if endpoint not in state["subscriptions"]:
            return None
        if not verify_push_owner(state, endpoint, provided_token):
            return "forbidden"
        del state["subscriptions"][endpoint]
        return "ok"

    try:
        outcome = private_subscriber_store.mutate_push(mutate)
    except Exception:
        app.logger.warning("Push unsubscribe unavailable")
        return {"error": "unavailable"}, 503
    if outcome == "forbidden":
        return {"error": "forbidden"}, 403
    return {"status": "unsubscribed"}


@app.route("/api/push/sync-favs", methods=["POST"])
def api_push_sync_favs():
    """Mirror /api/subscribers/sync for Web Push subscribers: lets a daily
    reminder job check 'want-to-go, not visited, closing in N days' without
    requiring the browser to also be linked to Messenger."""
    import private_subscriber_store
    from subscriber_mutations import sync_push, verify_push_owner

    data = request.get_json(silent=True) or {}
    endpoint = data.get("endpoint", "")
    provided_token = data.get("owner_token", "")
    if not endpoint:
        return {"error": "endpoint required"}, 400

    def mutate(state):
        if endpoint not in state["subscriptions"]:
            return "not_found"
        if not verify_push_owner(state, endpoint, provided_token):
            return "forbidden"
        sync_push(state, endpoint, data.get("favs", {}), data.get("visited", {}))
        return "ok"

    try:
        outcome = private_subscriber_store.mutate_push(mutate)
    except ValueError:
        return {"error": "invalid_request"}, 400
    except Exception:
        app.logger.warning("Push sync unavailable")
        return {"error": "unavailable"}, 503
    if outcome == "not_found":
        return {"error": "not subscribed"}, 404
    if outcome == "forbidden":
        return {"error": "forbidden"}, 403
    return {"status": "synced"}


@app.route("/api/archive")
def api_archive():
    """Archive JSON API for mylist visited tab."""
    from scraper import load_archive
    master = _load_master()
    museum_names = {m["id"]: m.get("name", {}) for m in master["museums"]}
    items = []
    for ex in load_archive():
        mid = ex.get("museum", "")
        names = museum_names.get(mid, {})
        key_raw = (names.get("zh", mid) or mid) + "__" + (ex.get("title_zh", "") or ex.get("title_en", ""))
        items.append({
            "key": key_raw,
            "title_zh": ex.get("title_zh", ""),
            "title_en": ex.get("title_en", ""),
            "museum": names.get("zh", mid),
            "museum_en": names.get("en", mid),
            "dates": ex.get("dates", ""),
            "artists": ex.get("artists", []),
        })
    return {"exhibitions": items}


@app.route("/venue/<museum_id>")
def venue_index(museum_id):
    from scraper import fetch_all_exhibitions
    lang = request.args.get("lang", "zh")
    if lang not in ("zh", "ja", "en"):
        lang = "zh"
    master = _load_master()
    venue = next((m for m in master["museums"] if m["id"] == museum_id), None)
    if venue is None:
        return "Venue not found", 404
    exhibitions = []
    for idx, ex in enumerate(e for e in fetch_all_exhibitions() if e.get("museum") == museum_id):
        exhibitions.append({
            "title": _get_display_title(ex, lang),
            "dates": ex.get("dates", ""),
            "detail_url": f"/exhibition/{museum_id}/{idx}?lang={lang}",
            "offsite_label": _offsite_label(ex, master, lang),
        })
    return render_template("venue_index.html", current_lang=lang,
        venue_name=_get_localized(venue["name"], lang),
        address=_get_localized(venue.get("address", {}), lang),
        official_url=venue.get("url", ""), exhibitions=exhibitions,
        museum_id=museum_id, has_coordinates=bool(venue.get("lat") and venue.get("lng")))


@app.route("/search")
def search():
    """展覧会・アーティスト・施設の横断検索。"""
    from scraper import fetch_all_exhibitions, get_artist_index
    lang = request.args.get("lang", "zh")
    if lang not in SEARCH_LABELS:
        lang = "zh"
    query = request.args.get("q", "").strip().lower()
    results = {"exhibitions": [], "artists": [], "museums": []}
    if query and len(query) >= 2:
        master = _load_master()
        museum_names = {m["id"]: _get_localized(m["name"], lang) for m in master["museums"]}
        # 展覧会検索（museum_ex_idxはトップページと同じ並び順で算出し、detail_urlを一致させる）
        museum_ex_counts = {}
        for ex in fetch_all_exhibitions():
            museum_id = ex.get("museum", "")
            museum_ex_idx = museum_ex_counts.get(museum_id, 0)
            museum_ex_counts[museum_id] = museum_ex_idx + 1
            haystack = " ".join([
                ex.get("title_en", ""), ex.get("title_zh", ""), ex.get("title_ja", ""),
                " ".join(ex.get("artists", [])), ex.get("curator", ""),
            ]).lower()
            if query in haystack:
                results["exhibitions"].append({
                    "title": _get_display_title(ex, lang),
                    "museum_name": museum_names.get(museum_id, museum_id),
                    "dates": ex.get("dates", ""),
                    "link": ex.get("link", ""),
                    "detail_url": exhibition_link(ex, lang, legacy_index=museum_ex_idx),
                    "artists": ex.get("artists", []),
                })
        # アーティスト検索
        index = get_artist_index()
        for key, info in index.items():
            if query in info["name"].lower():
                results["artists"].append({
                    "key": key,
                    "name": info["name"],
                    "count": len(info["exhibitions"]),
                })
        results["artists"].sort(key=lambda x: -x["count"])
        # 施設検索
        for m in master["museums"]:
            names_text = " ".join(str(v) for v in m.get("name", {}).values()).lower()
            if query in names_text:
                results["museums"].append({
                    "id": m["id"],
                    "name": _get_localized(m["name"], lang),
                    "url": m.get("url", ""),
                })
    return render_template(
        "search.html",
        labels=SEARCH_LABELS[lang],
        query=query,
        results=results,
        current_lang=lang,
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
    )


SEARCH_LABELS = {
    "en": {
        "title": "Search — Taiwan Art Now",
        "placeholder": "Search exhibitions, artists, museums…",
        "back": "Exhibitions",
        "exhibitions": "Exhibitions",
        "artists": "Artists",
        "museums": "Museums",
        "no_results": "No results.",
        "type_to_search": "Type at least 2 characters to search.",
    },
    "ja": {
        "title": "検索 — Taiwan Art Now",
        "placeholder": "展覧会・アーティスト・美術館を検索…",
        "back": "展覧会情報",
        "exhibitions": "展覧会",
        "artists": "アーティスト",
        "museums": "美術館",
        "no_results": "結果なし。",
        "type_to_search": "2文字以上入力してください。",
    },
    "zh": {
        "title": "搜尋 — Taiwan Art Now",
        "placeholder": "搜尋展覽、藝術家、美術館…",
        "back": "展覽資訊",
        "exhibitions": "展覽",
        "artists": "藝術家",
        "museums": "美術館",
        "no_results": "無結果。",
        "type_to_search": "請輸入2個字元以上進行搜尋。",
    },
}


@app.route("/artists")
def artists_index():
    """全アーティスト一覧ページ（展覧会数の多い順）。"""
    from scraper import get_artist_index
    lang = request.args.get("lang", "zh")
    if lang not in ARTIST_LABELS:
        lang = "zh"
    index = get_artist_index()
    artists_list = sorted(
        [{"key": k, "name": v["name"], "count": len(v["exhibitions"])}
         for k, v in index.items()],
        key=lambda x: -x["count"],
    )
    return render_template(
        "artists.html",
        labels=ARTIST_LABELS[lang],
        artists=artists_list,
        current_lang=lang,
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
    )


@app.route("/artist/<artist_key>")
def artist_detail(artist_key):
    """アーティスト個別ページ。"""
    from scraper import get_artist_index, MUSEUMS
    lang = request.args.get("lang", "zh")
    if lang not in ARTIST_LABELS:
        lang = "zh"
    index = get_artist_index()
    info = index.get(artist_key)
    if not info:
        # Real 404 status (fixed 2026-12-05 per ChatGPT's PR #137 review) --
        # this used to render the same content with an implicit 200, a soft
        # 404 that tells crawlers a nonexistent-artist URL is real indexable
        # content. Render the same friendly not-found page; only the status
        # code changes, so this stays a reasonable page for a human who hit
        # a renamed/removed artist link, not a bare error.
        return render_template(
            "artists.html",
            labels=ARTIST_LABELS[lang],
            artists=[],
            current_lang=lang,
            not_found=artist_key,
            canonical_url=_canonical_url(),
            hreflang_links=_hreflang_links(),
        ), 404
    master = _load_master()
    museum_names = {m["id"]: _get_localized(m["name"], lang) for m in master["museums"]}
    exhibitions = []
    for ex in info["exhibitions"]:
        exhibitions.append({
            "title": ex["title"],
            "dates": ex["dates"],
            "museum_name": museum_names.get(ex["museum"], ex["museum"]),
            "link": ex["link"],
        })
    return render_template(
        "artist_detail.html",
        labels=ARTIST_LABELS[lang],
        artist_name=info["name"],
        exhibitions=exhibitions,
        current_lang=lang,
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
    )


ARTIST_LABELS = {
    "en": {
        "title": "Artists — Taiwan Art Now",
        "subtitle": "Artists exhibiting in Taiwan",
        "back": "Exhibitions",
        "exhibitions": "Exhibitions",
        "venue": "Venue",
        "no_data": "No exhibition data available yet for this artist.",
    },
    "ja": {
        "title": "アーティスト一覧 — Taiwan Art Now",
        "subtitle": "台湾で展示中のアーティスト",
        "back": "展覧会情報",
        "exhibitions": "展覧会",
        "venue": "会場",
        "no_data": "このアーティストの展覧会データはまだありません。",
    },
    "zh": {
        "title": "藝術家 — Taiwan Art Now",
        "subtitle": "在台灣展出的藝術家",
        "back": "展覽資訊",
        "exhibitions": "展覽",
        "venue": "場地",
        "no_data": "暫無此藝術家的展覽資料。",
    },
}


_FB_EMBED_RE = re.compile(
    r"^https://(www\.)?facebook\.com/(reel/\d+|watch/?\?v=\d+|[A-Za-z0-9_.\-]+/(videos|posts)/[A-Za-z0-9_\-]+)/?$"
)


def _facebook_embed(url, compact=False):
    """Return (iframe_src, open_url, is_video) for a public Facebook reel/video/post URL, else None."""
    url = (url or "").strip().split("?", 1)[0] if "watch" not in (url or "") else (url or "").strip()
    if not url or not _FB_EMBED_RE.match(url):
        return None
    from urllib.parse import quote
    is_video = "/reel/" in url or "/videos/" in url or "/watch" in url
    kind = "video" if is_video else "post"
    if is_video:
        src = "https://www.facebook.com/plugins/%s.php?href=%s&show_text=false&width=560&height=314" % (kind, quote(url, safe=""))
    else:
        src = "https://www.facebook.com/plugins/%s.php?href=%s&show_text=true&width=500" % (kind, quote(url, safe=""))
    return src, url, is_video


@app.route("/exhibition/<museum_id>/<int:idx>")
def exhibition_detail(museum_id, idx):
    """展覧会個別ページ。"""
    lang = request.args.get("lang", "zh")
    from scraper import fetch_all_exhibitions
    master = _load_master()

    exhibitions = fetch_all_exhibitions()
    # museum_idに属する展覧会のidx番目
    museum_exs = [ex for ex in exhibitions if ex.get("museum") == museum_id]
    if idx >= len(museum_exs):
        return "Exhibition not found", 404

    ex = museum_exs[idx]
    return _render_exhibition_detail(ex, museum_id, idx, museum_exs, master, lang)


def _render_exhibition_detail(ex, museum_id, idx, museum_exs, master, lang, identity_seo=None):
    normalized, start_dt, end_dt = _normalize_dates(ex.get("dates", ""))

    # 施設情報
    museum_info = None
    for m in master["museums"]:
        if m["id"] == museum_id:
            museum_info = m
            break

    # 臨時休館・変更告知（type=notice、未来or当日分のみ）
    notices = []
    # 活動（オープニング・トークイベント・ワークショップ・参加企画等、type!=notice）
    # SNS（Facebook/Instagram、ログイン済みブラウザで確認）由来のものが多く、
    # 公式サイトの展覧会情報には出てこない場合が多い。終了日（date_endが
    # あればそちら、なければdate）が今日以降のもののみ表示。
    activities = []
    from datetime import datetime, timezone, timedelta
    today_date = datetime.now(timezone(timedelta(hours=8))).date()
    for evt in ex.get("events", []):
        if evt.get("type") == "notice":
            try:
                evt_date = datetime.strptime(evt["date"], "%Y/%m/%d").date()
            except (ValueError, KeyError):
                continue
            if evt_date < today_date:
                continue
            notices.append({
                "date": evt["date"],
                "time": evt.get("time", ""),
                "title": evt.get(f"title_{lang}", "") or evt.get("title_en", "") or evt.get("title_zh", ""),
                "note": evt.get(f"note_{lang}", "") or evt.get("note_en", "") or evt.get("note_zh", ""),
                "days_until": (evt_date - today_date).days,
            })
        else:
            try:
                evt_date = datetime.strptime(evt["date"], "%Y/%m/%d").date()
                evt_end_date = evt_date
                if evt.get("date_end"):
                    evt_end_date = datetime.strptime(evt["date_end"], "%Y/%m/%d").date()
            except (ValueError, KeyError):
                continue
            if evt_end_date < today_date:
                continue
            activities.append({
                "date": evt["date"],
                "date_end": evt.get("date_end", ""),
                "time": evt.get("time", ""),
                "title": evt.get(f"title_{lang}", "") or evt.get("title_en", "") or evt.get("title_zh", ""),
                "note": evt.get(f"note_{lang}", "") or evt.get("note_en", "") or evt.get("note_zh", ""),
                "source_url": evt.get("source_url", ""),
            })

    stable_key = _stable_key(museum_id, ex)

    # Other exhibitions at same museum
    other_exs = []
    for i, other in enumerate(museum_exs):
        if identity_seo:
            from scripts.exhibition_identity_eligibility import viewing_state
            if viewing_state(other, _normalize_dates) not in ("current", "upcoming"):
                continue
            if other.get("exhibition_id") == ex.get("exhibition_id") or other.get("museum") != museum_id:
                continue
            from scripts.exhibition_public_url import public_path
            try:
                detail_url = public_path(other, lang)
            except (ValueError, TypeError, AttributeError):
                continue
        else:
            if i == idx:
                continue
            detail_url = f"/exhibition/{museum_id}/{i}?lang={lang}"
        other_norm, other_start, other_end = _normalize_dates(other.get("dates", ""))
        other_exs.append({
            "title": _get_display_title(other, lang),
            "dates": other_norm,
            "days_left": _calc_days_left(other_end),
            "detail_url": detail_url,
        })

    display_title = _get_display_title(ex, lang)
    description_text = _get_description(ex, lang)
    museum_name = _get_localized(museum_info["name"], lang) if museum_info else museum_id
    museum_address = _get_localized(museum_info.get("address", {}), lang) if museum_info else ""
    # 会場マスターと異なる住所が展示行のlocationに明記されている場合（出張展・外部会場開催）は
    # 会場の住所・営業時間・地図ではなく、その展示のlocationを案内する（既存フィールドのみ使用）。
    offsite_text = ""
    if museum_info:
        from scripts.offsite_location import offsite_location
        offsite_text = offsite_location(ex, list((museum_info.get("address") or {}).values()))
    from scripts.venue_override import venue_override, override_text, override_name
    _ov = venue_override(ex, master.get("regions"))
    if _ov:
        offsite_text = override_text(_ov, lang) or offsite_text
    if offsite_text:
        museum_address = offsite_text
    museum_url = museum_info.get("url", "") if museum_info else ""
    event_url = f"https://taiwan-art-now.onrender.com/exhibition/{museum_id}/{idx}?lang={lang}"
    og_image_url = f"https://taiwan-art-now.onrender.com/og-image/exhibition/{museum_id}/{idx}"

    if identity_seo:
        event_url = identity_seo["event_url"]
        og_image_url = identity_seo.get("og_image_url", "")

    performers = [{"@type": "Person", "name": a} for a in ex.get("artists", [])[:5]]
    if not performers:
        performers = [{"@type": "Organization", "name": museum_name}]

    structured_data = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": display_title,
        "description": (description_text[:200] if description_text else f"{display_title}｜{museum_name}｜{normalized}"),
        "startDate": start_dt.strftime("%Y-%m-%d") if start_dt else "",
        "endDate": end_dt.strftime("%Y-%m-%d") if end_dt else "",
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
        "location": {
            "@type": "Place",
            "name": offsite_text or museum_name,
            "address": museum_address,
        },
        "performer": performers,
        "organizer": {
            "@type": "Organization",
            "name": museum_name,
            "url": museum_url or event_url,
        },
        "image": [og_image_url] if og_image_url else [],
        "url": event_url,
    }

    return render_template(
        "exhibition_detail_page.html",
        exhibition={
            "title": display_title,
            "title_zh": ex.get("title_zh", ""),
            "stable_key": stable_key,
            "dates": normalized,
            "days_left": _calc_days_left(end_dt),
            "days_until_start": _calc_days_until_start(start_dt),
            "artists": ex.get("artists", []),
            "curator": ex.get("curator", ""),
            "description": description_text,
            "link": ex.get("link", ""),
            "status": ex.get("status", "unknown"),
            "type": ex.get("type", ""),
            "notices": notices,
            "activities": activities,
            "fb_embed": _facebook_embed(ex.get("fb_embed")),
        },
        museum={
            "id": museum_id,
            "name": museum_name,
            "display_name": (override_name(_ov, lang) if _ov else "") or museum_name,
            "override_name": bool(_ov and override_name(_ov, lang)),
            "address": museum_address,
            "hours": "" if offsite_text else (_get_localized(museum_info.get("hours", {}), lang) if museum_info else ""),
            "offsite": bool(offsite_text),
            "hours_uncertain": museum_info.get("hours_uncertain", False) if museum_info else False,
            "url": museum_url,
            "closed_today": _is_closed_today(museum_info.get("closed_day"), museum_info.get("closed_days"), museum_info.get("temp_closure_start"), museum_info.get("temp_closure_end"), museum_info.get("closed_monthly_weekday"), museum_info.get("closed_monthly_nth", 1)) if museum_info else False,
        },
        current_lang=lang,
        museum_id=museum_id,
        idx=idx,
        other_exhibitions=other_exs,
        has_coordinates=bool(museum_info and museum_info.get("lat")) and not offsite_text,
        structured_data=structured_data,
        identity_seo=identity_seo,
        # Legacy (non-identity_seo) self-referencing canonical/hreflang --
        # the identity_seo branch has its own canonical/alternates (PR #108)
        # and ignores these; see exhibition_detail_page.html.
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
    )



@app.route("/og-image/exhibition/<museum_id>/<int:idx>")
def og_image_exhibition(museum_id, idx):
    """動的OGP画像生成（展示詳細ページ用）。"""
    from scraper import fetch_all_exhibitions

    exhibitions = fetch_all_exhibitions()
    museum_exs = [ex for ex in exhibitions if ex.get("museum") == museum_id]
    if idx >= len(museum_exs):
        return "", 404

    ex = museum_exs[idx]
    return _render_exhibition_og(ex, museum_id, _load_master())


def _render_exhibition_og(ex, museum_id, master):
    from PIL import Image, ImageDraw, ImageFont
    from io import BytesIO
    museum_info = next((m for m in master["museums"] if m["id"] == museum_id), None)
    museum_name = museum_info["name"].get("zh", museum_id) if museum_info else museum_id

    title_zh = ex.get("title_zh", "") or ex.get("title_en", "")
    title_en = ex.get("title_en", "")
    dates = ex.get("dates", "")
    artists = ex.get("artists", [])
    artist_str = " · ".join(artists[:3])
    if len(artists) > 3:
        artist_str += f" +{len(artists)-3}"

    import os
    import hashlib
    import random as rnd

    width, height = 1200, 630

    # CJK対応フォント（バンドル済みNoto Sans TC、繁体中文をそのまま表示するため必須）
    font_dir = os.path.join(os.path.dirname(__file__), "static", "fonts")
    bold_path = os.path.join(font_dir, "NotoSansTC-Bold.otf")
    regular_path = os.path.join(font_dir, "NotoSansTC-Regular.otf")

    try:
        title_font = ImageFont.truetype(bold_path, 56)
        sub_font = ImageFont.truetype(regular_path, 26)
        small_font = ImageFont.truetype(regular_path, 20)
        brand_font = ImageFont.truetype(bold_path, 22)
    except Exception:
        title_font = ImageFont.load_default()
        sub_font = ImageFont.load_default()
        small_font = ImageFont.load_default()
        brand_font = ImageFont.load_default()

    # カテゴリごとの配色（怪可愛系：濃色ベース＋差し色）
    cat_palettes = {
        "public": {"bg": "#161a2e", "accent": "#7dd3fc", "line": "#2a3560"},
        "commercial": {"bg": "#1a2620", "accent": "#86efac", "line": "#2d4a38"},
        "alternative": {"bg": "#26182e", "accent": "#f0abfc", "line": "#4a2a56"},
        "private": {"bg": "#2e1f16", "accent": "#fdba74", "line": "#5a3a28"},
    }
    museum_cat = "public"
    for m in master.get("museums", []):
        if m["id"] == museum_id:
            museum_cat = m.get("category", "public")
            break
    palette = cat_palettes.get(museum_cat, cat_palettes["public"])
    bg_color = palette["bg"]
    accent = palette["accent"]
    ln_color = palette["line"]

    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # タイトルからシードを作り、毎回同じ展示なら同じ模様になるようにする
    seed = int(hashlib.md5(title_zh.encode()).hexdigest()[:8], 16)
    rnd = rnd.Random(seed)
    for i in range(10):
        x, y = rnd.randint(0, width), rnd.randint(0, height)
        r = rnd.randint(40, 160)
        draw.ellipse([x - r, y - r, x + r, y + r], outline=ln_color, width=2)
    for i in range(50):
        x, y = rnd.randint(0, width), rnd.randint(0, height)
        s = rnd.randint(2, 5)
        draw.ellipse([x - s, y - s, x + s, y + s], fill=accent)

    # 左上にアクセントバー
    draw.rectangle([(0, 0), (10, height)], fill=accent)

    # タイトル（繁体中文）を折り返して表示。1行あたり最大14文字目安
    def wrap_cjk(text, max_chars):
        lines = []
        cur = ""
        for ch in text:
            cur += ch
            if len(cur) >= max_chars:
                lines.append(cur)
                cur = ""
        if cur:
            lines.append(cur)
        return lines[:3]

    title_lines = wrap_cjk(title_zh, 12)
    # 行数が多いほど開始位置を上げ、下の情報とぶつからないようにする
    ty = 240 - (len(title_lines) - 1) * 40
    for line in title_lines:
        draw.text((64, ty), line, fill="#000000", font=title_font)
        draw.text((60, ty - 4), line, fill="#ffffff", font=title_font)
        ty += 72

    # 英題（あれば小さく添える）
    if title_en and title_en != title_zh:
        draw.text((60, ty + 6), title_en[:60], fill=accent, font=sub_font)
        ty += 40

    info_y = ty + 40
    draw.text((60, info_y), museum_name, fill="#dddddd", font=sub_font)
    info_y += 34
    if dates:
        draw.text((60, info_y), dates, fill="#999999", font=small_font)
        info_y += 30
    if artist_str:
        draw.text((60, info_y), artist_str[:50], fill="#999999", font=small_font)

    # ブランドフッター
    draw.text((60, height - 60), "Taiwan Art Now", fill=accent, font=brand_font)

    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    from flask import send_file
    return send_file(buf, mimetype="image/png")


@app.route("/nearby/<museum_id>")
def nearby(museum_id):
    """指定施設の近くにある他の展示を返すAPIエンドポイント。"""
    import math
    lang = request.args.get("lang", "zh")
    master = _load_master()
    from scraper import fetch_all_exhibitions

    # 対象施設を探す
    target = None
    for m in master["museums"]:
        if m["id"] == museum_id:
            target = m
            break
    if not target or not target.get("lat"):
        return json.dumps({"error": "museum not found or no coordinates"}, ensure_ascii=False), 404

    lat1, lng1 = target["lat"], target["lng"]

    # 展覧会データ取得
    exhibitions = fetch_all_exhibitions()
    from scripts.offsite_location import offsite_location
    addr_by_museum = {m["id"]: list((m.get("address") or {}).values()) for m in master["museums"]}
    ex_by_museum = {}
    for ex in exhibitions:
        mid = ex.get("museum", "")
        if mid != museum_id:
            # 外部会場で開催中の展示は会場座標からの距離が成り立たないため近隣一覧から除外
            if offsite_location(ex, addr_by_museum.get(mid, [])):
                continue
            ex_by_museum.setdefault(mid, []).append(ex)

    # 距離計算（簡易ハーバーサイン）
    def distance_km(lat2, lng2):
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng/2)**2
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

    # 近い施設を距離順で取得（5km以内）
    nearby_list = []
    for m in master["museums"]:
        if m["id"] == museum_id or not m.get("lat"):
            continue
        # Skip closed venues
        is_closed = _is_closed_today(m.get("closed_day"), m.get("closed_days"), m.get("temp_closure_start"), m.get("temp_closure_end"), m.get("closed_monthly_weekday"), m.get("closed_monthly_nth", 1))
        if is_closed:
            continue
        dist = distance_km(m["lat"], m["lng"])
        if dist <= 5.0:
            exs = ex_by_museum.get(m["id"], [])
            if exs:
                venue_name = _get_localized(m["name"], lang)
                hours = _get_localized(m.get("hours", {}), lang)
                ex_items = []
                for i, ex in enumerate(exs[:3]):
                    normalized, start_dt, end_dt = _normalize_dates(ex.get("dates", ""))
                    # Find exhibition index in full museum list for detail_url
                    all_museum_exs = [e for e in exhibitions if e.get("museum") == m["id"]]
                    ex_idx = next((j for j, e in enumerate(all_museum_exs) if e.get("title_zh") == ex.get("title_zh")), i)
                    ex_items.append({
                        "title": _get_display_title(ex, lang),
                        "dates": normalized or ex.get("dates", ""),
                        "days_left": _calc_days_left(end_dt),
                        "days_until_start": _calc_days_until_start(start_dt),
                        "fav_key": m["id"] + "__" + (ex.get("title_zh", "") or ex.get("title_en", "") or ""),
                        "detail_url": exhibition_link(ex, lang, legacy_index=ex_idx),
                    })
                nearby_list.append({
                    "museum_id": m["id"],
                    "name": venue_name,
                    "address": _get_localized(m.get("address", {}), lang),
                    "hours": hours,
                    "closed_today": is_closed,
                    "distance_km": round(dist, 1),
                    "exhibitions": ex_items,
                })

    nearby_list.sort(key=lambda x: x["distance_km"])
    return render_template(
        "nearby.html",
        museum_id=museum_id,
        museum_name=_get_localized(target["name"], lang),
        museum_address=_get_localized(target.get("address", {}), lang),
        nearby=nearby_list[:5],
        current_lang=lang,
        canonical_url=_canonical_url(),
        hreflang_links=_hreflang_links(),
    )


@app.route("/calendar.ics")
def calendar_ics():
    """全展覧会のiCalカレンダーフィード。"""
    from scraper import fetch_all_exhibitions
    import re

    exhibitions = fetch_all_exhibitions()
    master = _load_master()
    museum_names = {m["id"]: m["name"].get("zh", m["name"].get("en", "")) for m in master["museums"]}

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Taiwan Art Now//EN",
        "CALSCALE:GREGORIAN",
        "X-WR-CALNAME:Taiwan Art Now",
    ]

    for ex in exhibitions:
        dates = ex.get("dates", "")
        date_matches = re.findall(r"(\d{4})[./\-](\d{1,2})[./\-](\d{1,2})", dates)
        if len(date_matches) < 2:
            continue
        try:
            sy, sm, sd = int(date_matches[0][0]), int(date_matches[0][1]), int(date_matches[0][2])
            ey, em, ed = int(date_matches[1][0]), int(date_matches[1][1]), int(date_matches[1][2])
        except (ValueError, IndexError):
            continue

        title = ex.get("title_zh") or ex.get("title_en") or ""
        museum = museum_names.get(ex.get("museum", ""), "")
        link = ex.get("link", "")
        uid = f"{ex.get('museum','')}-{sy}{sm:02d}{sd:02d}-{title[:10]}@taiwanartnow"

        lines.extend([
            "BEGIN:VEVENT",
            f"DTSTART;VALUE=DATE:{sy}{sm:02d}{sd:02d}",
            f"DTEND;VALUE=DATE:{ey}{em:02d}{ed:02d}",
            f"SUMMARY:{title}",
            f"LOCATION:{museum}",
            f"URL:{link}" if link else "",
            f"UID:{uid}",
            "END:VEVENT",
        ])

    lines.append("END:VCALENDAR")
    ical = "\r\n".join(l for l in lines if l)

    return ical, 200, {
        "Content-Type": "text/calendar; charset=utf-8",
        "Content-Disposition": "attachment; filename=taiwan-art-now.ics",
    }


@app.route("/event.ics")
def event_ics():
    """単一イベントのiCalファイルを生成する。"""
    title = request.args.get("title", "Event")
    date = request.args.get("date", "")
    time_str = request.args.get("time", "")
    venue = request.args.get("venue", "")
    note = request.args.get("note", "")

    if not date:
        return "Missing date", 400

    date_clean = date.replace("/", "")
    if time_str:
        h, m = time_str.split(":")[:2]
        dtstart = f"{date_clean}T{h}{m}00"
        dtend_h = str(int(h) + 2).zfill(2)
        dtend = f"{date_clean}T{dtend_h}{m}00"
    else:
        dtstart = date_clean
        dtend = date_clean

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Taiwan Art Now//Event//EN",
        "BEGIN:VEVENT",
        f"DTSTART;TZID=Asia/Taipei:{dtstart}",
        f"DTEND;TZID=Asia/Taipei:{dtend}",
        f"SUMMARY:{title}",
        f"LOCATION:{venue}",
        f"DESCRIPTION:{note}",
        "BEGIN:VALARM",
        "TRIGGER:-P1D",
        "ACTION:DISPLAY",
        "DESCRIPTION:Reminder",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    ical = "\r\n".join(lines)
    return ical, 200, {
        "Content-Type": "text/calendar; charset=utf-8",
        "Content-Disposition": f"attachment; filename=event-{date_clean}.ics",
    }


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/add-to-home")
def add_to_home():
    lang = request.args.get("lang", "zh")
    return render_template("add_to_home.html", current_lang=lang)


@app.route("/feature/tainan-sweetness")
def feature_tainan_sweetness():
    return render_template("feature_tainan_sweetness.html")


@app.route("/feature/tainan-sweetness-v2")
def feature_tainan_sweetness_v2():
    _require_preview_token()
    lang = request.args.get("lang", "zh")
    if lang not in TAINAN_SWEETNESS_TEXT:
        lang = "zh"
    html_lang = "zh-Hant" if lang == "zh" else "ja"
    return render_template(
        "feature_tainan_sweetness_v2.html",
        t=TAINAN_SWEETNESS_TEXT[lang], lang=lang, html_lang=html_lang,
        preview_qs=f"&preview={PREVIEW_TOKEN}",
    )


@app.route("/feature/tainan-art-map")
def feature_tainan_art_map():
    _require_preview_token()
    return render_template("feature_tainan_artmap.html")


@app.route("/api/weather")
def weather_api():
    """CWA 36hr forecast proxy."""
    import urllib.request as urllib_req
    import ssl
    cwa_key = os.environ.get("CWA_API_KEY", "")
    if not cwa_key:
        return json.dumps({"error": "no key"}), 500
    url = f"https://opendata.cwa.gov.tw/api/v1/rest/datastore/F-C0032-001?Authorization={cwa_key}&format=JSON"
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        req = urllib_req.Request(url)
        with urllib_req.urlopen(req, timeout=10, context=ctx) as resp:
            data = json.loads(resp.read())
        locations = data.get("records", {}).get("location", [])
        result = {}
        for loc in locations:
            name = loc["locationName"]
            we = loc["weatherElement"]
            wx = we[0]["time"][0]["parameter"]["parameterName"]
            wx_code = we[0]["time"][0]["parameter"]["parameterValue"]
            rain = we[1]["time"][0]["parameter"]["parameterName"]
            temp_min = we[2]["time"][0]["parameter"]["parameterName"]
            temp_max = we[4]["time"][0]["parameter"]["parameterName"]
            result[name] = {"wx": wx, "code": wx_code, "rain": rain, "min": temp_min, "max": temp_max}
        return json.dumps(result, ensure_ascii=False), 200, {"Content-Type": "application/json", "Cache-Control": "public, max-age=1800"}
    except Exception as e:
        return json.dumps({"error": str(e)}), 500


# CWA county name -> internal region id (matches REGION_ORDER)
CWA_COUNTY_TO_REGION = {
    "臺北市": "taipei", "台北市": "taipei",
    "新北市": "new_taipei",
    "桃園市": "taoyuan",
    "新竹市": "hsinchu", "新竹縣": "hsinchu",
    "宜蘭縣": "yilan",
    "基隆市": "keelung",
    "臺中市": "taichung", "台中市": "taichung",
    "彰化縣": "changhua",
    "南投縣": "nantou",
    "嘉義市": "chiayi", "嘉義縣": "chiayi",
    "臺南市": "tainan", "台南市": "tainan",
    "高雄市": "kaohsiung",
    "屏東縣": "pingtung",
    "花蓮縣": "hualien",
    "臺東縣": "taitung", "台東縣": "taitung",
    "苗栗縣": "miaoli",
    "澎湖縣": "penghu",
    # 金門縣 / 連江縣: no matching region in REGION_ORDER, alerts for
    # these counties are dropped rather than mapped to the wrong region.
}

# Alert types severe enough to plausibly close exhibition venues AND rare
# enough that showing them stays meaningful. Deliberately excludes 豪雨/大雨/強風:
# Taiwan's monsoon and squall patterns make heavy-rain/wind advisories a
# near-daily occurrence in some region, which would keep the banner
# permanently visible and defeat its purpose as a warning. Earthquakes are
# handled separately (intensity>=4 threshold) so they aren't listed here.
DISASTER_ALERT_KEYWORDS = ("颱風", "海嘯", "土石流", "龍捲風")


@app.route("/api/disaster-alerts")
def disaster_alerts_api():
    """Active typhoon/heavy-rain warnings by region + recent strong earthquakes
    by region. Returns only alerts severe enough to plausibly affect whether
    venues open — not a general weather feed.

    Response shape:
      {"regions": {region_id: {"weather": [phenomena,...], "earthquake": {...}|None}}}
    """
    import urllib.request as urllib_req
    import ssl
    from datetime import datetime, timezone, timedelta

    cwa_key = os.environ.get("CWA_API_KEY", "")
    if not cwa_key:
        return json.dumps({"error": "no key"}), 500

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    tw_tz = timezone(timedelta(hours=8))
    now = datetime.now(tw_tz)

    def _fetch(dataset_id):
        url = f"https://opendata.cwa.gov.tw/api/v1/rest/datastore/{dataset_id}?Authorization={cwa_key}&format=JSON"
        req = urllib_req.Request(url)
        with urllib_req.urlopen(req, timeout=10, context=ctx) as resp:
            return json.loads(resp.read())

    # CWA's validTime timestamps ("2026-07-17 23:00:00") have no timezone —
    # they're always Taiwan local time, so attach tw_tz explicitly.
    def _parse_tw_time(s):
        dt = datetime.fromisoformat(s.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=tw_tz)
        return dt

    weather_by_region = {}
    try:
        data = _fetch("W-C0033-001")
        for rec in data.get("records", {}).get("location", []):
            county = rec.get("locationName", "")
            region_id = CWA_COUNTY_TO_REGION.get(county)
            if not region_id:
                continue
            for hazard in rec.get("hazardConditions", {}).get("hazards", []):
                info = hazard.get("info", {})
                phenomena = info.get("phenomena", "")
                if not any(kw in phenomena for kw in DISASTER_ALERT_KEYWORDS):
                    continue
                end_str = hazard.get("validTime", {}).get("endTime", "")
                try:
                    if _parse_tw_time(end_str) < now:
                        continue
                except ValueError:
                    pass
                weather_by_region.setdefault(region_id, set()).add(phenomena)
    except Exception as e:
        logger.warning("disaster_alerts_api: warning fetch failed: %s", e)

    eq_by_region = {}
    try:
        eq_data = _fetch("E-A0015-001")
        quakes = eq_data.get("records", {}).get("Earthquake", [])
        if quakes:
            latest = quakes[0]
            eq_info = latest.get("EarthquakeInfo", {})
            origin_time = eq_info.get("OriginTime", "")
            try:
                is_recent = (now - _parse_tw_time(origin_time)).total_seconds() < 6 * 3600
            except ValueError:
                is_recent = False
            if is_recent:
                magnitude = eq_info.get("EarthquakeMagnitude", {}).get("MagnitudeValue")
                epicenter = eq_info.get("Epicenter", {}).get("Location", "")
                # ShakingArea includes both per-county entries and summary
                # "最大震度N級地區" rows whose CountyName lists multiple
                # counties comma/dot-separated — split those out too.
                for area in latest.get("Intensity", {}).get("ShakingArea", []):
                    try:
                        level = int(str(area.get("AreaIntensity", "")).replace("級", "").strip() or 0)
                    except (ValueError, TypeError):
                        continue
                    if level < 4:
                        continue
                    for county in re.split("[、,]", area.get("CountyName", "")):
                        region_id = CWA_COUNTY_TO_REGION.get(county.strip())
                        if not region_id:
                            continue
                        existing = eq_by_region.get(region_id)
                        if not existing or level > existing["max_intensity"]:
                            eq_by_region[region_id] = {
                                "magnitude": magnitude,
                                "max_intensity": level,
                                "epicenter": epicenter,
                                "time": origin_time,
                            }
    except Exception as e:
        logger.warning("disaster_alerts_api: earthquake fetch failed: %s", e)

    all_region_ids = set(weather_by_region) | set(eq_by_region)
    regions = {
        rid: {
            "weather": sorted(weather_by_region.get(rid, [])),
            "earthquake": eq_by_region.get(rid),
        }
        for rid in all_region_ids
    }
    result = {"regions": regions}
    return json.dumps(result, ensure_ascii=False), 200, {"Content-Type": "application/json", "Cache-Control": "public, max-age=600"}


MESSENGER_VERIFY_TOKEN = os.environ.get("MESSENGER_VERIFY_TOKEN", "")
MESSENGER_PAGE_TOKEN = os.environ.get("MESSENGER_PAGE_TOKEN", "")


@app.route("/webhook", methods=["GET"])
def webhook_verify():
    """Meta Webhook verification (GET request)."""
    mode = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if (mode == "subscribe" and MESSENGER_VERIFY_TOKEN
            and token == MESSENGER_VERIFY_TOKEN and isinstance(challenge, str)):
        return challenge, 200
    return "Forbidden", 403


def _load_subscribers():
    import private_subscriber_store
    return private_subscriber_store.load_messenger()


def _save_subscribers(data):
    import private_subscriber_store
    private_subscriber_store.save_messenger(data)


VAPID_PUBLIC_KEY = os.environ.get("VAPID_PUBLIC_KEY", "")
VAPID_PRIVATE_KEY = os.environ.get("VAPID_PRIVATE_KEY", "")
VAPID_CLAIMS_EMAIL = os.environ.get("VAPID_CLAIMS_EMAIL", "mailto:contact@taiwan-art-now.onrender.com")


def _load_push_subscribers():
    import private_subscriber_store
    return private_subscriber_store.load_push()


def _save_push_subscribers(data):
    import private_subscriber_store
    private_subscriber_store.save_push(data)


def send_web_push(subscription_info, title, body, url="/"):
    """Send a single Web Push notification. Returns False (and drops the
    subscription) if the browser reports it as gone (410/404) — endpoints
    expire when a user uninstalls/clears the PWA."""
    from pywebpush import webpush, WebPushException
    try:
        webpush(
            subscription_info=subscription_info,
            data=json.dumps({"title": title, "body": body, "url": url}),
            vapid_private_key=VAPID_PRIVATE_KEY,
            vapid_claims={"sub": VAPID_CLAIMS_EMAIL},
            timeout=10,
        )
        return True
    except WebPushException as e:
        status = getattr(e.response, "status_code", None)
        if status in (404, 410):
            return False
        app.logger.warning("Web push failed: %s", e)
        return True  # keep subscription; likely a transient error
    except Exception as e:
        app.logger.warning("Web push failed: %s", e)
        return True


def broadcast_web_push(title, body, url="/"):
    """Send to every stored subscription, pruning ones the browser reports gone."""
    if not VAPID_PRIVATE_KEY:
        return 0
    subs = _load_push_subscribers()
    sent = 0
    alive = {}
    for endpoint, info in subs.get("subscriptions", {}).items():
        if send_web_push(info, title, body, url):
            alive[endpoint] = info
            sent += 1
        # dropped (expired) subscriptions are simply not carried over
    if len(alive) != len(subs.get("subscriptions", {})):
        subs["subscriptions"] = alive
        _save_push_subscribers(subs)
    return sent


ADMIN_SENDER_ID = "27481470654840665"


def _add_subscriber(sender_id, ref_code=None):
    from datetime import datetime, timezone, timedelta
    subs = _load_subscribers()
    is_new = False
    if sender_id not in subs["users"]:
        subs["users"][sender_id] = {
            "subscribed_at": datetime.now(timezone(timedelta(hours=8))).isoformat(),
            "weekly_digest": True,
            "fav_alerts": True,
        }
        is_new = True
    # Always update ref if provided (handles existing users connecting from new device)
    if ref_code:
        subs["users"][sender_id]["ref"] = ref_code
        if "refs" not in subs:
            subs["refs"] = {}
        subs["refs"][ref_code] = sender_id
    if is_new or ref_code:
        _save_subscribers(subs)
    if is_new and sender_id != ADMIN_SENDER_ID:
        _notify_admin_new_subscriber(sender_id)
    return is_new


def _try_mark_meta_verified(ref_code, sender_id):
    """Best-effort bridge from a candidate code into the private browser-claim
    handshake (messenger_browser_claim.issue_pair/mark_meta_verified). Called
    both with Meta's referral `ref` and with raw incoming message text (see
    the plain-text check below): most of the time the candidate matches
    nothing and mark_meta_verified safely no-ops (its UPDATE affects 0 rows).
    Returns True only on an actual match, so callers can short-circuit normal
    message handling for a successful connect. Never let a failure here
    affect the existing subscriber/reply flow.
    """
    try:
        from messenger_browser_claim import mark_meta_verified
        from private_subscriber_store import _connect
        with _connect() as conn:
            return mark_meta_verified(conn, messenger_code=ref_code, verified_sender_id=sender_id)
    except Exception:
        return False


def _notify_admin_new_subscriber(new_sender_id):
    page_token = os.environ.get("MESSENGER_PAGE_TOKEN", "")
    if not page_token:
        return
    subs = _load_subscribers()
    count = len(subs["users"])
    _send_messenger_reply(ADMIN_SENDER_ID,
        f"📢 新規登録！ (合計{count}人)\nsender_id: {new_sender_id}")


def _send_messenger_reply(sender_id, text):
    import urllib.request as urllib_req
    page_token = os.environ.get("MESSENGER_PAGE_TOKEN", "")
    if not page_token:
        return
    payload = json.dumps({
        "recipient": {"id": sender_id},
        "message": {"text": text},
    }).encode()
    req = urllib_req.Request(
        f"https://graph.facebook.com/v18.0/me/messages?access_token={page_token}",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        urllib_req.urlopen(req, timeout=10)
    except Exception:
        pass


@app.route("/webhook", methods=["POST"])
def webhook_receive():
    """Receive signed Meta messages and persist private inbox submissions."""
    import urllib.request as urllib_req
    from datetime import datetime, timezone, timedelta

    # Verify the raw body before processing any user-controlled event.
    # Configure META_APP_SECRET in Render before merging/deploying this change.
    from webhook_security import verify_meta_webhook
    if not verify_meta_webhook(request.get_data(cache=True),
                               request.headers.get("X-Hub-Signature-256", "")):
        abort(403)
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or body.get("object") not in ("page", "instagram"):
        return "Bad Request", 400
    entries = body.get("entry", [])
    if not isinstance(entries, list):
        return "Bad Request", 400
    # Validate the entire batch before any subscription or message side effects.
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("messaging", []), list):
            return "Bad Request", 400
        for event in entry.get("messaging", []):
            if not isinstance(event, dict) or not isinstance(event.get("sender"), dict):
                return "Bad Request", 400
            if not isinstance(event["sender"].get("id"), str) or not event["sender"]["id"]:
                return "Bad Request", 400
            for field in ("message", "postback", "referral"):
                if field in event and not isinstance(event[field], dict):
                    return "Bad Request", 400
            message = event.get("message", {})
            if not isinstance(message.get("attachments", []), list):
                return "Bad Request", 400
            if not isinstance(message.get("text", ""), str):
                return "Bad Request", 400
            for attachment in message.get("attachments", []):
                if not isinstance(attachment, dict) or not isinstance(attachment.get("payload", {}), dict):
                    return "Bad Request", 400
    channel = "Instagram" if body["object"] == "instagram" else "Messenger"
    for entry in entries:
        for event in entry.get("messaging", []):
            sender_id = event["sender"]["id"]

            # Handle standalone referral (existing user clicks m.me?ref=xxx)
            referral = event.get("referral", {})
            if referral and not event.get("postback") and not event.get("message"):
                ref_code = referral.get("ref", "")
                if ref_code:
                    _add_subscriber(sender_id, ref_code=ref_code)
                    _try_mark_meta_verified(ref_code, sender_id)
                    _send_messenger_reply(sender_id,
                        "✓ 已連結 / Connected\n\n"
                        "🌐 https://taiwan-art-now.onrender.com/")
                continue

            # Handle postback (Get Started / Ice Breakers)
            postback = event.get("postback", {})
            referral_from_postback = event.get("referral", {}) or postback.get("referral", {})
            ref_code = referral_from_postback.get("ref", "") if referral_from_postback else ""
            if ref_code:
                _try_mark_meta_verified(ref_code, sender_id)
            if postback:
                payload = postback.get("payload", "")
                if payload == "SUBSCRIBE_NOTIFICATIONS":
                    is_new = _add_subscriber(sender_id, ref_code=ref_code)
                    if is_new:
                        _send_messenger_reply(sender_id,
                            "🎨 歡迎！你已訂閱每週展覽通知。\n\n"
                            "也歡迎隨時傳送：\n"
                            "📌 想掲載的展覽名稱或URL\n"
                            "📍 想知道附近有什麼展覽\n\n"
                            "🌐 taiwan-art-now.onrender.com\n\n"
                            "─────\n"
                            "Welcome! You're subscribed to weekly exhibition updates.\n\n"
                            "Feel free to send:\n"
                            "📌 Exhibition info you'd like listed\n"
                            "📍 Ask what's nearby\n\n"
                            "━━━━━\n"
                            "取消: 輸入「取消」/ Unsubscribe: type \"stop\"")
                    else:
                        _send_messenger_reply(sender_id,
                            "✓ 已訂閱\n\n"
                            "歡迎傳送展覽資訊或詢問附近展覽 📌📍\n\n"
                            "━━━━━\n"
                            "取消: 輸入「取消」")
                    continue

            message = event.get("message", {})
            text = message.get("text", "")
            attachments = message.get("attachments", [])

            image_urls = [a["payload"]["url"] for a in attachments if a.get("type") == "image" and a.get("payload", {}).get("url")]

            if not text and not image_urls:
                continue

            # Handle a pending /connect-devices code sent as a plain message.
            # Standalone referral delivery for an m.me?ref= link is not
            # reliable from every client (confirmed 2026-12-02: opening the
            # link did not deliver a referral event at all in testing), so
            # the connect flow's primary path is the user pasting the shown
            # code as a message. _try_mark_meta_verified safely no-ops (False)
            # for any text that isn't an outstanding challenge, so this is
            # harmless to attempt on every incoming message.
            if text and not image_urls and _try_mark_meta_verified(text.strip(), sender_id):
                _send_messenger_reply(sender_id,
                    "✓ 裝置已連結，可以回到瀏覽器頁面繼續。\n\n"
                    "─────\n"
                    "✓ 端末の連携が完了しました。ブラウザのページに戻ってください。\n\n"
                    "─────\n"
                    "✓ Device connected -- you can go back to the browser page now.")
                continue

            # Handle unsubscribe keywords
            text_lower = text.strip().lower()
            if text_lower in ("取消", "unsubscribe", "解除", "退訂", "stop", "登録解除"):
                subs = _load_subscribers()
                if sender_id in subs["users"]:
                    del subs["users"][sender_id]
                    _save_subscribers(subs)
                    _send_messenger_reply(sender_id,
                        "✓ 已取消訂閱，不會再收到通知。\n\n"
                        "如需重新訂閱: 輸入「訂閱」\n\n"
                        "─────────────────\n\n"
                        "✓ Unsubscribed. You won't receive further notifications.\n\n"
                        "To re-subscribe: type \"subscribe\"")
                else:
                    _send_messenger_reply(sender_id,
                        "目前尚未訂閱。\n\nNot currently subscribed.")
                continue

            # Handle re-subscribe keywords
            if text_lower in ("訂閱", "subscribe", "登録", "開始"):
                _add_subscriber(sender_id)
                _send_messenger_reply(sender_id,
                    "🎨 已訂閱！每週三將收到展覽結束提醒。\n\n"
                    "🌐 https://taiwan-art-now.onrender.com/\n\n"
                    "─────────────────\n\n"
                    "🎨 Subscribed! Weekly updates on exhibitions ending soon.\n\n"
                    "🌐 https://taiwan-art-now.onrender.com/?lang=en\n\n"
                    "━━━━━━━━━━\n"
                    "取消訂閱 Unsubscribe: 輸入「取消」或「unsubscribe」")
                continue

            # Persist user submission before changing subscriber state.
            # Private intake only. Never create public GitHub issues for user messages.
            # Failure returns 503 so Meta can retry delivery; no public fallback.
            from private_inbox import store_inbound, event_key_for
            try:
                is_new_message = store_inbound(channel, sender_id, text, image_urls,
                                               event_key_for(channel, sender_id, event))
            except Exception:
                # Do not log exception details: database errors can contain private values.
                app.logger.error("Private inbound message persistence failed")
                return "Service Unavailable", 503

            # A replay is already persisted: do not repeat subscription writes.
            if is_new_message:
                _add_subscriber(sender_id)

    return "OK", 200


SITE_URL = "https://taiwan-art-now.onrender.com"

# Private browser-claim handshake (see docs/ai-handoff/DECISIONS.md). Reuses
# the same DB connector the webhook already relies on. The rate limiter
# resolves the client identity from request.remote_addr, which is only
# trustworthy because of the ProxyFix(x_for=1) applied above -- without
# that, this would be the exact raw-X-Forwarded-For risk
# private_claim_limiter_adapter.py's own docstring warns against. The
# limiter fails closed (503 "unavailable") if TAN_RATE_LIMIT_HMAC_KEY is not
# configured; it is configured in Render as of 2026-12-02.
from private_browser_claim_routes import claim_blueprint
from private_messenger_api_routes import messenger_blueprint
from private_subscriber_store import _connect as _private_db_connect
import private_subscriber_store as _private_subscriber_store
from private_claim_limiter_adapter import build_claim_limiter


def _trusted_client_identity(req):
    return req.remote_addr or ""


app.config.setdefault("TAN_CANONICAL_ORIGIN", SITE_URL)
app.config.setdefault("TAN_PRIVATE_DB_CONNECT", _private_db_connect)
app.config.setdefault("TAN_PRIVATE_MESSENGER_STORE", _private_subscriber_store)
app.config.setdefault("TAN_PRIVATE_CLAIM_LIMITER", build_claim_limiter(
    _private_db_connect, _trusted_client_identity,
    secret=os.environ.get("TAN_RATE_LIMIT_HMAC_KEY", "")))
app.register_blueprint(claim_blueprint)
app.register_blueprint(messenger_blueprint)


@app.post("/api/private-auth/initiate")
def private_auth_initiate():
    """Issue a fresh Messenger-code/browser-secret pair to start the private
    browser-claim handshake (messenger_browser_claim.issue_pair). No browser
    UI calls this yet (see DECISIONS.md) -- it exists so the handshake's
    server half can be tested and reviewed independently of that UI.
    Per-request rate limiting is deliberately deferred for the same reason
    noted above the blueprint registration; issue_pair's own TTL cap (max
    900s per challenge) bounds exposure regardless.
    """
    from browser_cookie_security import require_same_origin
    from messenger_browser_claim import issue_pair
    allowed = app.config.get("TAN_CANONICAL_ORIGIN")
    if not require_same_origin(
        request.method, request.headers.get("Origin"), allowed,
        request.headers.get("Sec-Fetch-Site"),
    ):
        return jsonify(error="forbidden"), 403
    connector = app.config.get("TAN_PRIVATE_DB_CONNECT")
    if not callable(connector):
        return jsonify(error="unavailable"), 503
    try:
        with connector() as conn:
            messenger_code, browser_secret = issue_pair(conn)
    except Exception:
        app.logger.warning("Private auth initiate unavailable")
        return jsonify(error="unavailable"), 503
    response = jsonify(messenger_code=messenger_code, browser_secret=browser_secret)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/connect-devices")
def connect_devices_page():
    """Browser-side UI driving the private browser-claim handshake (calls
    /api/private-auth/initiate then /api/private-auth/claim). Safe to expose
    today even though the handshake is still inert in production (no schema
    migration, no TAN_RATE_LIMIT_HMAC_KEY yet) -- both endpoints already fail
    closed with a clear "try again later" message in that case."""
    return render_template("connect_devices.html", current_lang=request.args.get("lang", "ja"))


@app.route("/robots.txt")
def robots_txt():
    body = f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n"
    return Response(body, mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    """全展覧会・アーティスト・固定ページのURLを列挙するサイトマップ。
    Organic Search流入がゼロだった原因調査(2026-08-06)で robots.txt/sitemap.xml が
    どちらも存在しないことが判明したため新設。"""
    from scraper import fetch_all_exhibitions, get_artist_index

    urls = [
        {"loc": f"{SITE_URL}/", "changefreq": "daily", "priority": "1.0"},
        {"loc": f"{SITE_URL}/artists", "changefreq": "weekly", "priority": "0.6"},
        {"loc": f"{SITE_URL}/taishin", "changefreq": "monthly", "priority": "0.5"},
        {"loc": f"{SITE_URL}/featured", "changefreq": "weekly", "priority": "0.6"},
        {"loc": f"{SITE_URL}/archive", "changefreq": "weekly", "priority": "0.4"},
        {"loc": f"{SITE_URL}/essays", "changefreq": "weekly", "priority": "0.6"},
        {"loc": f"{SITE_URL}/essays/001", "changefreq": "monthly", "priority": "0.6"},
        {"loc": f"{SITE_URL}/essays/001/second", "changefreq": "monthly", "priority": "0.6"},
    ]

    exhibitions = fetch_all_exhibitions()
    by_museum = {}
    for ex in exhibitions:
        mid = ex.get("museum", "")
        by_museum.setdefault(mid, []).append(ex)
    for mid, exs in by_museum.items():
        for idx in range(len(exs)):
            urls.append({
                "loc": f"{SITE_URL}/exhibition/{mid}/{idx}",
                "changefreq": "weekly",
                "priority": "0.8",
            })

    # /nearby/<id> only ever 404s when the venue has no lat/lng (see the
    # `nearby()` route) -- that's the only condition checked here.
    for m in _load_master()["museums"]:
        if m.get("lat"):
            urls.append({
                "loc": f"{SITE_URL}/nearby/{m['id']}",
                "changefreq": "weekly",
                "priority": "0.4",
            })

    for artist_key in get_artist_index().keys():
        urls.append({
            "loc": f"{SITE_URL}/artist/{artist_key}",
            "changefreq": "monthly",
            "priority": "0.5",
        })

    entries = "\n".join(
        f"  <url><loc>{u['loc']}</loc><changefreq>{u['changefreq']}</changefreq><priority>{u['priority']}</priority></url>"
        for u in urls
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        "</urlset>"
    )
    return Response(xml, mimetype="application/xml")


import threading as _artouch_threading
_artouch_lock = _artouch_threading.Lock()
_last_artouch_update = None
_ARTOUCH_MIN_INTERVAL = 3600  # seconds


@app.route("/health")
def health():
    """ヘルスチェック用（cron ping向け軽量エンドポイント）。
    バックグラウンドで1アーティストのARTouch記事を更新する。"""
    import threading
    import time as _time
    global _last_artouch_update
    now = _time.monotonic()
    # Monitors ping every few minutes; the update is a slow outbound scrape
    # that competes for the small CPU, so run it at most once per interval.
    with _artouch_lock:
        due = _last_artouch_update is None or now - _last_artouch_update >= _ARTOUCH_MIN_INTERVAL
        if due:
            _last_artouch_update = now
    if due:
        threading.Thread(target=_update_one_artist_activity, daemon=True).start()
    return "ok", 200


@app.route("/health/db")
def health_db():
    """DB keep-alive: one trivial query so a free-tier database sees activity.
    Never cached; reports ok/unavailable without exposing details."""
    connector = app.config.get("TAN_PRIVATE_DB_CONNECT")
    status, code = "unavailable", 503
    if callable(connector):
        try:
            with connector() as conn, conn.cursor() as cur:
                cur.execute("select 1")
                cur.fetchone()
            status, code = "ok", 200
        except Exception:
            app.logger.warning("DB keep-alive failed")
    resp = make_response(status, code)
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _update_one_artist_activity():
    """1アーティストのARTouch記事を更新する（ローテーション）。"""
    import urllib.parse
    try:
        from curl_cffi import requests as cffi_requests
        from bs4 import BeautifulSoup
    except ImportError:
        return

    activities_path = os.path.join(os.path.dirname(__file__), "artist_activities.json")
    try:
        with open(activities_path, "r", encoding="utf-8") as f:
            activities = json.load(f)
    except Exception:
        return

    artists = list(activities.get("artists", {}).keys())
    if not artists:
        return

    # ローテーション: generated timestamp のハッシュで決定
    import hashlib
    gen = activities.get("generated", "")
    idx = int(hashlib.md5(gen.encode()).hexdigest(), 16) % len(artists)
    # 次のアーティスト
    target_en = artists[(idx + 1) % len(artists)]
    artist_data = activities["artists"].get(target_en, {})
    zh = artist_data.get("artist_zh", "")
    if not zh:
        return

    try:
        import re
        query = urllib.parse.quote(zh)
        url = f"https://artouch.com/?s={query}"
        resp = cffi_requests.get(url, impersonate="chrome", timeout=15)
        if resp.status_code != 200:
            return
        soup = BeautifulSoup(resp.text, "lxml")
        links = soup.find_all("a", href=re.compile(r"content-\d+\.html"))
        seen = set()
        articles = []
        for a in links:
            href = a.get("href", "")
            title = a.get_text(strip=True)
            if href not in seen and title and len(title) > 10:
                seen.add(href)
                articles.append({"title": title[:100], "url": href, "source": "ARTouch"})
        if articles:
            activities["artists"][target_en]["articles"] = articles[:10]
            activities["generated"] = __import__("datetime").datetime.now().isoformat()
            text = json.dumps(activities, ensure_ascii=False, indent=2)
            text = re.sub(r"[\ud800-\udfff]", "", text)
            with open(activities_path, "w", encoding="utf-8") as f:
                f.write(text)
    except Exception:
        pass


@app.route("/api/submit", methods=["POST"])
def submit_request():
    """ユーザー投稿を受け付け、GitHub Issues に作成する。"""
    import urllib.request as urllib_req

    data = request.get_json(silent=True) or {}
    text = data.get("text", "").strip()
    lat = data.get("lat")
    lng = data.get("lng")
    image_url = data.get("image_url", "")

    if not text and not lat and not image_url:
        return json.dumps({"error": "empty"}), 400

    body_parts = []
    if text:
        body_parts.append(f"**Message:** {text}")
    if lat and lng:
        body_parts.append(f"**Location:** [{lat}, {lng}](https://www.google.com/maps?q={lat},{lng})")
    if image_url:
        body_parts.append(f"**Image:** ![photo]({image_url})")
    from datetime import datetime, timezone, timedelta
    tw_now = datetime.now(timezone(timedelta(hours=8)))
    body_parts.append(f"**Submitted:** {tw_now.isoformat()}")

    issue_body = "\n\n".join(body_parts)
    issue_data = json.dumps({
        "title": f"[User Request] {text[:50] or 'Location submission'}",
        "body": issue_body,
        "labels": ["user-request"],
    }).encode()

    gh_token = os.environ.get("GH_TOKEN", "")
    if gh_token:
        req = urllib_req.Request(
            "https://api.github.com/repos/taiwan-chodofu/taiwan-art-now/issues",
            data=issue_data,
            headers={
                "Authorization": f"token {gh_token}",
                "Content-Type": "application/json",
                "Accept": "application/vnd.github.v3+json",
            },
            method="POST",
        )
        try:
            urllib_req.urlopen(req, timeout=10)
        except Exception:
            pass

    return json.dumps({"ok": True}), 200


@app.route("/essays")
def editorial_index():
    return render_template("essay.html", title="文章", description="Taiwan Art Now 藝術評論", canonical="https://taiwan-art-now.onrender.com/essays", paragraphs=[], second_available=True)


@app.route("/essays/001")
def editorial_001():
    from pathlib import Path
    from urllib.parse import urlencode
    manuscript = (Path(__file__).resolve().parent / "editorial" / "001.txt").read_text(encoding="utf-8").strip()
    body, appendix, sources, footer = manuscript.split("\n\n⸻\n\n")
    title, *paragraphs = body.split("\n\n")
    appendix_heading, *appendix_paragraphs = appendix.split("\n\n")
    source_heading, intro, *blocks = sources.split("\n\n")
    groups = []
    for block in blocks:
        if re.match(r"^0[1-5]｜", block):
            groups.append({"title": block, "items": []})
        else:
            label, url = block.rsplit("\n", 1)
            groups[-1]["items"].append({"label": label, "url": url})
    canonical = "https://taiwan-art-now.onrender.com/essays/001"
    return render_template(
        "essay.html", title=title, description="關於投票與身體的複數性",
        canonical=canonical, paragraphs=paragraphs, appendix=appendix_paragraphs,
        reference_intro=intro, references=groups, second_available=True,
        line_url="https://social-plugins.line.me/lineit/share?" + urlencode({"url": canonical}),
        facebook_url="https://www.facebook.com/sharer/sharer.php?" + urlencode({"u": canonical}),
    )


@app.route("/essays/001/second")
def editorial_001_second():
    from pathlib import Path
    from urllib.parse import urlencode
    from flask import abort
    path = Path(__file__).resolve().parent / "editorial" / "001-second.txt"
    if not path.is_file():
        abort(404)
    manuscript = path.read_text(encoding="utf-8").strip()
    body, separator, backmatter = manuscript.partition("\n---\n")
    if not separator:
        abort(404)
    blocks = re.split(r"\n\s*\n", body.strip())
    title = blocks.pop(0).removeprefix("# ").strip()
    paragraphs, chapters = [], []
    for block in blocks:
        if block.startswith("## ") and re.match(r"^## [ⅠⅡⅢⅣⅤⅥⅦⅧ]", block):
            chapters.append({"id": f"chapter-{len(chapters)+1}", "title": block[3:].strip(), "paragraphs": []})
        elif block.startswith("## ") or block in ("Taiwan Art Now", "第二稿｜投票之後"):
            continue
        else:
            (chapters[-1]["paragraphs"] if chapters else paragraphs).append(block)
    if len(chapters) != 8:
        abort(404)
    appendix_text, separator, sources = backmatter.partition("### 參考資料｜References")
    if not separator:
        abort(404)
    appendix = [b.replace("**", "") for b in re.split(r"\n\s*\n", appendix_text.strip()) if not b.startswith(("### ", "---"))]
    references = []
    for line in sources.splitlines():
        line = line.strip()
        if line.startswith("**") and line.endswith("**"):
            references.append({"title": line.strip("*"), "items": []})
        elif line.startswith("- ") and references:
            references[-1]["items"].append({"label": line[2:], "url": None})
        elif line.startswith("https://") and references and references[-1]["items"]:
            items = references[-1]["items"]
            if items[-1]["url"]:
                items.append({"label": line, "url": line})
            else:
                items[-1]["url"] = line
    canonical = "https://taiwan-art-now.onrender.com/essays/001/second"
    return render_template(
        "essay.html", title=title, description="論投票與身體的複數性",
        canonical=canonical, paragraphs=paragraphs, chapters=chapters,
        appendix=appendix, references=references, reference_intro="",
        second_available=True, second_edition=True,
        line_url="https://social-plugins.line.me/lineit/share?" + urlencode({"url": canonical}),
        facebook_url="https://www.facebook.com/sharer/sharer.php?" + urlencode({"u": canonical}),
    )


@app.route("/og-image/essays/001")
@app.route("/og-image/essays/001/second")
def editorial_og_001():
    from PIL import Image, ImageDraw, ImageFont
    from io import BytesIO
    from pathlib import Path
    from flask import send_file
    fonts = Path(app.root_path) / "static" / "fonts"
    bold = fonts / "NotoSansTC-Bold.otf"
    regular = fonts / "NotoSansTC-Regular.otf"
    img = Image.new("RGB", (1200, 630), "#f5f3ed")
    draw = ImageDraw.Draw(img)
    draw.text((64, 52), "TAIWAN ART NOW / ESSAY 001", font=ImageFont.truetype(str(bold), 25), fill="#171717")
    draw.line((64, 108, 1136, 108), fill="#aaa69e", width=1)
    draw.rectangle((860, 145, 1135, 420), fill="#171717")
    draw.text((64, 220), "既是一，", font=ImageFont.truetype(str(bold), 78), fill="#171717")
    draw.text((64, 320), "又不只是一", font=ImageFont.truetype(str(bold), 78), fill="#171717")
    draw.text((64, 455), "論投票與身體的複數性" if request.path.endswith("/second") else "關於投票與身體的複數性", font=ImageFont.truetype(str(regular), 32), fill="#171717")
    draw.line((64, 535, 1136, 535), fill="#aaa69e", width=1)
    draw.text((64, 560), "第二稿｜投票之後" if request.path.endswith("/second") else "TAIWAN ART NOW", font=ImageFont.truetype(str(regular), 23), fill="#171717")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png", max_age=86400)


@app.route("/essays/001/exhibition")
def editorial_exhibition_001():
    from flask import redirect
    from scraper import fetch_all_exhibitions
    matches = []
    index = 0
    for ex in fetch_all_exhibitions():
        if ex.get("museum") != "fotoaura":
            continue
        if ex.get("link") == "https://www.facebook.com/events/1464742292528914/":
            matches.append(index)
        index += 1
    if len(matches) == 1:
        return redirect(f"/exhibition/fotoaura/{matches[0]}?lang=zh", code=302)
    return redirect("/search?q=100%E6%AD%B2&lang=zh", code=302)


def _warm_exhibition_cache():
    """Build the exhibition cache right after the process starts, so the first visitor
    after a deploy/restart does not pay for a synchronous scrape (cache.json is not
    in git, so every fresh deploy starts without it; on Render's small CPU that first
    request took several seconds)."""
    try:
        fetch_all_exhibitions()
        _load_master()
    except Exception as exc:  # warm-up must never break startup
        print(f"cache warm-up skipped: {exc}")


if os.environ.get("RENDER"):  # Render sets RENDER=true; keep tests/local runs unaffected
    import threading as _threading
    _threading.Thread(target=_warm_exhibition_cache, daemon=True).start()


if __name__ == "__main__":
    app.run(debug=True, port=5050)
