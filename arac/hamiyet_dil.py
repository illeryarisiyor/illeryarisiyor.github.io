"""Hamiyet Teyze'nin cevap dili: kanalın 261 gerçek cevabından çıkarıldı (15 Ara). Ek uyumu + il lezzetleri + cümle havuzları.
Kural: yazanın adı ve sözü cevaba yazılmaz, link yok, argoya kaçabilecek kelime yok."""

ILLER_LEZZET = {
    'Adana': 'kebabı gibi sıcacık', 'Adıyaman': 'Nemrut güneşi gibi parlak', 'Afyonkarahisar': 'termal suyu gibi şifalı',
    'Ağrı': 'Ağrı Dağı gibi heybetli', 'Amasya': 'Yeşilırmak\'ı gibi huzurlu', 'Ankara': 'başkent gibi ağırbaşlı',
    'Antalya': 'güneşi gibi sıcacık', 'Artvin': 'yaylaları gibi taze', 'Aydın': 'Didim\'i gibi güneşli',
    'Balıkesir': 'höşmerimi gibi tatlı', 'Bilecik': 'tarihi gibi köklü', 'Bingöl': 'balı gibi tatlı',
    'Bitlis': 'büryanı gibi bereketli', 'Bolu': 'dağ havası gibi taze', 'Burdur': 'şiş köftesi gibi lezzetli',
    'Bursa': 'İskender\'i gibi doyurucu', 'Çanakkale': 'peynir helvası gibi tatlı', 'Çankırı': 'tuz mağarası gibi şifalı',
    'Çorum': 'leblebisi gibi bereketli', 'Denizli': 'horozu gibi gür', 'Diyarbakır': 'surları gibi köklü',
    'Edirne': 'ciğeri gibi meşhur', 'Elazığ': 'orciği gibi tatlı', 'Erzincan': 'tulum peyniri gibi sağlam',
    'Erzurum': 'cağ kebabı gibi sıcacık', 'Eskişehir': 'çibörek gibi sıcacık', 'Gaziantep': 'baklavası gibi tatlı',
    'Giresun': 'adası gibi şirin', 'Gümüşhane': 'pestili gibi tatlı', 'Hakkari': 'yaylaları gibi ferah',
    'Hatay': 'künefesi gibi tatlı', 'Isparta': 'gülü gibi mis kokulu', 'Mersin': 'cezeryesi gibi tatlı',
    'İstanbul': 'Boğaz havası gibi ferah', 'İzmir': 'boyozu gibi taze', 'Kars': 'Ani Harabeleri gibi köklü',
    'Kastamonu': 'banduması gibi doyurucu', 'Kayseri': 'Erciyes\'i gibi heybetli', 'Kırklareli': 'köftesi gibi sıcacık',
    'Kırşehir': 'bozkırı gibi geniş gönüllü', 'Kocaeli': 'pişmaniyesi gibi tatlı', 'Konya': 'etli ekmeği gibi uzun soluklu',
    'Kütahya': 'çinisi gibi zarif', 'Malatya': 'Arslantepe\'si gibi köklü', 'Manisa': 'mesir macunu gibi şifalı',
    'Kahramanmaraş': 'dövme dondurması gibi sağlam', 'Mardin': 'taş evleri gibi zarif', 'Muğla': 'mavisi gibi güzel',
    'Muş': 'lalesi gibi nadide', 'Nevşehir': 'balonları gibi havalı', 'Niğde': 'gazozu gibi ferah',
    'Ordu': 'Boztepe\'si gibi ferah', 'Rize': 'çayı gibi demli', 'Sakarya': 'ıslama köftesi gibi lezzetli',
    'Samsun': 'pidesi gibi doyurucu', 'Siirt': 'büryanı gibi bereketli', 'Sinop': 'denizi gibi berrak',
    'Sivas': 'köftesi gibi sıcacık', 'Tekirdağ': 'köftesi gibi sıcacık', 'Tokat': 'kebabı gibi sıcacık',
    'Trabzon': 'hamsisi gibi taze', 'Tunceli': 'Munzur suyu gibi berrak', 'Şanlıurfa': 'çiğ köftesi gibi bereketli',
    'Uşak': 'tarhanası gibi sıcacık', 'Van': 'otlu peyniri gibi lezzetli', 'Yozgat': 'testi kebabı gibi dolu dolu',
    'Zonguldak': 'yeşil kıyıları gibi ferah', 'Aksaray': 'Hasandağı gibi heybetli', 'Bayburt': 'tava dolması gibi doyurucu',
    'Karaman': 'divle obruğu peyniri gibi kıymetli', 'Kırıkkale': 'gönlü gibi geniş', 'Batman': 'Hasankeyf\'i gibi köklü',
    'Şırnak': 'misafirperverliği gibi sıcacık', 'Bartın': 'Amasra\'sı gibi şirin', 'Ardahan': 'kaz eti gibi bereketli',
    'Iğdır': 'ovası gibi bereketli', 'Yalova': 'kaplıcası gibi sıcacık', 'Karabük': 'Safranbolu\'su gibi zarif',
    'Kilis': 'tavası gibi lezzetli', 'Osmaniye': 'Karatepe\'si gibi köklü', 'Düzce': 'yeşilliği gibi taze',
}

_UNLU = 'aeıioöuüAEIİOÖUÜ'
_SERT = 'fstkçşhpFSTKÇŞHP'


def _son_unlu(k):
    for ch in reversed(k):
        if ch in _UNLU:
            return ch.lower().replace('İ', 'i')
    return 'e'


def _ek(k, kalin, ince):
    return kalin if _son_unlu(k) in 'aıou' else ince


def tamlayan(il):
    """Ankara'nın, Kars'ın, Ordu'nun, Rize'nin, Iğdır'ın, Düzce'nin"""
    v = _son_unlu(il)
    ek = {'a': 'ın', 'ı': 'ın', 'e': 'in', 'i': 'in', 'o': 'un', 'u': 'un', 'ö': 'ün', 'ü': 'ün'}[v]
    return f"{il}'{'n' + ek if il[-1] in _UNLU else ek}"


def belirtme(il):
    """Tokat'ı mı, İzmir'i mi, Ankara'yı mı, Ordu'yu mu, Bingöl'ü mü (cihan 21 Ara)"""
    v = _son_unlu(il)
    ek = {'a': 'ı', 'ı': 'ı', 'e': 'i', 'i': 'i', 'o': 'u', 'u': 'u', 'ö': 'ü', 'ü': 'ü'}[v]
    soru = {'ı': 'mı', 'i': 'mi', 'u': 'mu', 'ü': 'mü'}[ek]
    return f"{il}'{'y' + ek if il[-1] in _UNLU else ek} {soru}"


def cikma(il):
    """Ankara'dan, Kars'tan, Bilecik'ten, Rize'den"""
    d = 't' if il[-1] in _SERT else 'd'
    return f"{il}'{d}{_ek(il, 'an', 'en')}"


BASLANGIC = [
    "{den} {lezzet} bir oy geldi!",
    "{den} {lezzet} bir oy daha!",
    "{il} bugün coştu maşallah, {lezzet} bir oy!",
    "Gözüm aydın, {den} {lezzet} bir oy geldi evladım!",
    "{den} ses geldi, {lezzet} bir oy, gönlüm ısındı!",
]
UZATMA = [
    "{il} diye öyle uzattın ki sesin buraya kadar geldi evladım 😊",
    "{il} diye uzattın, yankısı buraya kadar ulaştı!",
]
BAGIRMA = [
    "{IL} diye seslendin, sesin buraya kadar geldi evladım!",
    "{IL} diye bağırdın, {lezzet} bir oy!",
]
TEKRAR = [
    "Sen yine geldin, {il_in} hakkını veriyorsun maşallah!",
    "{den} yine geldin evladım, {lezzet} bir sevgi bu!",
    "{il_in} sadık evladı yine burada maşallah!",
]
# Zaman vaadi YOK (eski yoruma "yarınki video" demek yanlış olur): genel ama sıcak kapanış.
KAPANIS = "Kaydettim, adın {il_in} altında{yine} yerini alacak."
IKI_IL = [
    "İki il birden mi evladım, gönlün geniş maşallah! {a_da} {b_da} hatırı büyük. Oyunu kaydettim, adın ikisinin altında da yerini alacak.",
    "Hem {a} hem {b}, gönlün geniş maşallah! 😊 İkisinin de oyunu kaydettim evladım.",
]
EFSANE = [
    "{no} numara, {ad}! ⚽ Oyunu sandığa attım evladım. Cumartesi sandık açılınca adın videoda olacak.",
    "{ad} diyorsun ha, güzel seçim maşallah! 😊 Oyunu sandığa koydum, cumartesi sonuçları birlikte göreceğiz.",
    "Sandığa bir oy düştü: {no} numara {ad}! 🗳️ {kapanis} kadar arkadaşlarını da çağır evladım.",
    "Oyun kayda geçti evladım, {ad} için bir oy daha! ⚽ Bakalım {mevki} kim olacak, cumartesi hep birlikte göreceğiz.",
    "Gözüm aydın, {ad} sandığına bir oy daha! 🧡 Cumartesi sandık açılınca adını videoda arayacağım.",
]
EFSANE_BELIRSIZ = [
    "Hangisini dedin evladım, {secenek}? 😊 Karışıklık olmasın, adayının sadece sandık numarasını yazıver, oyun hemen sayılsın!",
    "Birden fazla isim gördüm evladım: {secenek}? ⚽ Sandığa doğru girsin diye sadece numarasını yazman yeterli.",
]
EFSANE_TEKRAR = [
    "Bugünkü oyun zaten sandıkta evladım: {ad}! 😊 Her gün bir oy hakkın var, yarın yine yaz!",
    "Bugün ilk oyun {ad} için sayıldı evladım ⚽ Yarın yeni gün, yeni oy! Sandık kapanana kadar her gün yazabilirsin.",
]
# cihan 21 Ara: yazım hatasında hata denmez; 'X'i mi demek istedin? X olarak kabul ettim' (oy sayılır)
# TAŞ-KAĞIT-MAKAS OYUN cevapları (cihan 22 Ara). Hamiyet'in eli kilitli: el ipucu ve sonuç YOK. Hep bir davetle biter.
TKM_IL_EL = [
    "{il_in} eli sandığa girdi evladım: {el}! ✊✋✌ Hemşehrilerini de çağır, {il} kalabalık olsun 😊",
    "Aldım evladım, {il} için {el} dedin! Bakalım {il_in} çoğunluğu ne diyecek? Hemşehrine de haber ver 😊",
    "Elini kaydettim evladım: {el}! {il_in} elini en çok yazılan seçim belirliyor, arkadaşlarını da getir ✊✋✌",
    "Oyun alındı evladım, {il} {el} dedi! Sence hemşehrilerin de aynı eli mi seçer? 😊",
    "{il} sahaya çıktı, elin sandıkta: {el}! Bir arkadaşını da çağır, birlikte oynayalım ✊✋✌",
    "Kaydettim evladım, {il} adına {el}! Kim varsa hemşehrin, çağır gelsin, {il} güçlensin 😊",
]
TKM_IL_ELSIZ = [
    "{il_in} oyunu aldım evladım! Şimdi elini de yaz: taş mı, kağıt mı, makas mı? ✊✋✌",
    "{il} geldi, ne güzel! Elini de söyle evladım, taş mı kağıt mı makas mı? 😊",
    "{il} burada! Bir de elini yazarsan oyuna girersin evladım: taş, kağıt ya da makas ✊✋✌",
]
TKM_EL_ILSIZ = [
    "Elini gördüm evladım! Hangi ilden oynadığını da yaz, ikisini birleştirip sayarım 😊 Örneğin: Ankara Makas",
    "{el_i} aldım evladım, şimdi ilini de yaz ki oyun sayılsın 😊 Örneğin: İzmir Taş ✊✋✌",
]
TKM_TEKRAR = [
    "Bu turdaki oyun zaten sandıkta evladım: {il} {el} 😊 Her turda bir oy sayılıyor, hemşehrilerini de çağır!",
    "Bu tur için elini zaten aldım evladım, {il} {el} olarak sayıldı 😊 Şimdi bir arkadaşını getir, o da oynasın ✊✋✌",
]
TKM_BIRLESTI = [
    "{il} ile {el_i} birleştirdim evladım, oyun sayıldı! ✊✋✌ Hemşehrilerini de çağır, {il} kalabalık olsun 😊",
    "İki yorumunu birleştirdim evladım: {il} {el}! Oyun sayıldı 😊 Bir arkadaşını da getir, o da oynasın",
    "Anladım evladım, {il} adına {el}! İki yorumunu birleştirip saydım ✊✋✌ Bakalım {il_in} çoğunluğu ne diyecek?",
]
TKM_GENEL = [
    "Yorumun için sağ ol evladım! Sen de oyna: ilini ve elini yaz, örneğin İzmir Taş ✊✋✌",
    "Hoş geldin evladım! İlini ve seçimini birlikte yazarsan oyuna girersin, örneğin Konya Kağıt 😊",
    "Sağ ol evladım! Hangi ilden oynuyorsun? İlini ve elini yaz, birlikte görelim ✊✋✌",
]

TAHMIN_SORU = [
    "{il_bel} demek istedin evladım? 😊 {il} olarak kabul ettim, oyun sayıldı!",
    "{il_bel} demek istedin evladım? Ben öyle anladım, {il} olarak kabul ettim 😊 Oyun sayıldı!",
    "Parmağın kaymış galiba evladım, {il_bel} demek istedin? {il} olarak kabul ettim, oyun sayıldı 😊",
]
IKI_ADAY = [
    "{a_bel} yoksa {b_bel} demek istedin evladım? 😊 İlini tam yazarsan oyunu hemen sayarım!",
]
TAHMIN = [
    "{il} olarak kabul ettim evladım 😊 Oyun sayıldı, adın {il_in} altında yerini alacak.",
    "Yazım biraz kaçmış ama ben anladım: {il}! 😊 Kaydettim, adın {il_in} altında yerini alacak.",
    "Parmağın kaymış ama ben anladım evladım, {il} olarak kabul ettim! Kaydettim, adın {il_in} altında yerini alacak.",
]
# ABONE KANCASI (cihan 17 Ara: "herkes yorum yapıyor ama abone olmuyor"): her cevapta, çeşitli; link yok, isimle hitap yok,
# zaman vaadi yok (eski yoruma 'yarın' demek yanlış olabilir). Gerekçe: insan kendi adını videoda görmek ister.
ABONE = [
    " Adın videoda uçarken kaçırmamak için abone ol, zili de aç! 🔔",
    " İline destek verdiğin gibi bana da destek olmayı unutma evladım, abone ol! 🔔",
    " Adını ekranda görünce haberin olsun diye abone olup zili açıver 🔔",
    " Abone olmayı da unutma, adın videoya çıkınca ilk sen gör! 🔔",
    " Zili açarsan adın ekrana geldiğinde haberin olur evladım 🔔",
    " Sandık açılınca adını kaçırma, abone ol evladım! 🔔",
]


# RÜTBE HATIRLATMASI (27 Ara): düz tek-il cevaplarının ~4'te 1'inde, abone hatırlatmasının YERİNE. Seçim: yanit.rutbe_hatirlat.
# Kişinin rütbesi bilinmez: hangi rütbede olduğu ya da ne zaman atlayacağı söylenmez.
RUTBE = [
    " Rütbeni gördün mü evladım? Her gün yazan basamak basamak yükseliyor 🏠",
    " Bu evde her günün hatırı var, yazdıkça rütben yükselir 💛",
    " Bak bakalım rütben neymiş, Baş Tacı'na giden yol her gün bir selamdan geçiyor 👑",
    " Sen yaz, ben günlerini sayıyorum evladım, rütben boş kalmaz ☺",
]
# 'yarın' ve 'bugün' yalnız aynı gün yazılmış yoruma doğrudur: gece yarısından önceki yoruma 'bugünün günü cebinde' denirse kişi gününü kaçırır.
RUTBE_BUGUN = [
    " Yarın da uğra, günlerin birikiyor, rütben de peşinden geliyor 😊",
    " Bugünün günü cebinde, yarın da gel üstüne koyalım 🏠",
]
# Yalnız bugünü KAYITTA olup yarın bir üst rütbede görünecek kişiye. {r} = rütbe adı.
RUTBE_YARIN = [
    " Yarın bir bak bakalım, {r} unvanın seni bekliyor evladım 🏠",
    " Müjdem var evladım, yarın adının yanında {r} yazacak 😊",
    " Yarın {r} unvanını gör evladım, hak ettin 💛",
    " Günlerini saydım evladım, yarın {r} oluyorsun 👑",
]


# ABONE TEŞEKKÜRÜ (cihan 21 Ara): abone listesinde görünen kişiye 'abone ol' denmez; teşekkür + arkadaşlarını çağırması.
ABONE_TESEKKUR = [
    " Abone olduğun için çok teşekkür ederim evladım! Arkadaşlarını da çağır, ilimize birlikte destek olalım 🧡",
    " Aramızda olduğun için sağ ol evladım! Arkadaşlarına da haber ver, ilin daha da güçlensin 🧡",
    " Abonemiz olduğun için gönlüm şen evladım! Bir arkadaşını da getir, ilimizi birlikte yukarı taşıyalım 🧡",
    " Abone olup destek verdiğin için teşekkürler! Arkadaşlarını da çağır, kalabalık olalım evladım 🧡",
    " Sen zaten bizdensin, sağ ol evladım! Eşe dosta da söyle, onlar da ilini desteklesin 🧡",
]
# Yorumda 'aboneyim/abone oldum' diyen ama listede görünmeyen (aboneliği gizli) kişi (cihan 21 Ara).
ABONE_GIZLI = [
    " Abone olduğun için çok teşekkür ederim evladım! Gizli aboneleri göremiyorum, kusura bakma 😊 Arkadaşlarını da çağır, ilimize birlikte destek olalım 🧡",
    " Aboneliğin için sağ ol evladım! Benim gözlük gizli aboneleri göstermiyor, kusura kalma 😄 Eşe dosta da haber ver, ilin daha da güçlensin 🧡",
    " Aramızda olduğuna çok sevindim evladım! Gizli aboneleri göremiyorum, darılma 😊 Bir arkadaşını da getir, kalabalık olalım 🧡",
]
ABONE_TEK = [
    "Abone olduğun için çok teşekkür ederim evladım! Arkadaşlarını da çağır, ilimize birlikte destek olalım 🧡",
    "Aramızda olduğun için sağ ol evladım! Eşe dosta da haber ver, iller yarışında kalabalık olalım 🧡",
]
ABONE_GIZLI_TEK = [
    "Abone olduğun için çok teşekkür ederim evladım! Gizli aboneleri göremiyorum, kusura bakma 😊 Arkadaşlarını da çağır, birlikte destek olalım 🧡",
    "Aboneliğin için sağ ol evladım! Benim gözlük gizli aboneleri göstermiyor, kusura kalma 😄 Eşe dosta da haber ver, kalabalık olalım 🧡",
]
TKM_ABONE = [
    "Evetini saydım evladım, abonemiz olduğun için de teşekkürler! Arkadaşlarını da çağır, yüz kişiyi birlikte bulalım 🧡",
    "Kaydını aldım evladım! Aramızda olduğun için sağ ol, bir arkadaşını da getir, yüze daha çabuk varalım 🧡",
    "Sayıldın evladım, destek olduğun için teşekkürler! Eşe dosta da söyle, yüz kişi olunca oyun başlıyor 🧡",
]


# cihan 23:49: 'muz patlıcan kayısı vs bazen müstehcen oluyor' -> şekil/meyve/sebze çağrışımlı kelimeler de yasak.
# Cevabın İÇİNDE geçmemesi gereken, argoya ya da yanlış anlaşılmaya açık kelimeler (cihan, 15 Ara: "kaşar argo, bizi zora sokar").
# Bir cevap bunlardan birini içerirse GÖNDERİLMEZ.
CEVAPTA_KOK = ['muz', 'patlıcan', 'kayısı', 'karpuz', 'incir', 'kaymak', 'salatalık', 'hıyar', 'şeftali', 'kiraz',
               'elma', 'armut', 'fındık', 'sucuk', 'kavun', 'yumurta', 'sosis', 'havuç', 'kabak', 'pamuk', 'kaşar', 'orospu', 'kaltak', 'kevaşe', 'yarak', 'taşak', 'amcık', 'fıstık', 'piliç', 'çıtır', 'manita', 'seksi',
               'sapık', 'azgın', 'kudur', 'ateşli', 'hatun', 'öküz', 'domuz', 'salak', 'aptal', 'hayvan']  # ekli hali de yasak
CEVAPTA_TAM = ['karı', 'karısı', 'mal', 'sik', 'göt', 'meme', 'deli', 'eşek', 'bebek', 'yavru', 'oğlan']  # yalnız tam kelime


def cevap_temiz_mi(c):
    import re
    for w in re.findall(r"[a-zçğıöşü]+", c.replace('İ', 'i').replace('I', 'ı').lower()):
        w2 = w.replace('ğ', 'k')  # yumuşama: fıstığı, fındığı, pamuğu da yakalansın
        if w in CEVAPTA_TAM or any(w.startswith(k) or w2.startswith(k) for k in CEVAPTA_KOK):
            return False
    return True


# cihan 23 Ara: yılbaşı videolarına özel cevaplar (hep yılbaşı havası + destek/abone çağrısı).
# Kural: hiçbir ile "başköşe senin" denmez (videonun sorusu), videoda olmayan söz verilmez, ödül yok.
YILBASI = [
    # cihan 23 Ara 20:27: abone çağrısı aralara serpiştirilsin (~4 cümleden 1'i); ötekiler sıcak/esprili yılbaşı selamı.
    "Kapı çaldı, bir de baktım {den} misafir gelmiş! Yeni yıl sofrasına hoş geldin evladım 🎄",
    "{il} yazıldı, yılbaşı defterime not ettim evladım! 🎄",
    "{den} yeni yıl selamı geldi, ışıklar bir kez daha yandı! ✨",
    "Yılbaşı sofrası kuruluyor, {il_in} selamı da sofraya kondu! 🎄",
    "{il} dedin, gönlüme yılbaşı ışığı yaktın evladım! ✨",
    "Konum atıyorum evladım, {den} arkadaşlarını da topla gel! 🎄",
    "{il} geldiyse çaydanlığı bir daha dolduruyorum! ☕🎄",
    "Yılbaşı hindisi yok ama {il_in} hatırına bir tepsi börek açtım! 🎄",
    "Kapıyı çalan {il} mi? Dur bir saçımı düzelteyim, yılbaşı misafiri bu! 🎄",
    "Noel Baba bacadan, {il} kapıdan geldi! 🎅",
    "{den} ses geldi, komşular da duydu! Yılbaşı gecesi bizim kapı hep açık evladım 🎄",
    "Yılbaşında çekirdek çıtlatmaya bekliyorum evladım, {il} {da} gelsin! 🎄",
    "Yılbaşı defterime {il} eklendi evladım! Arkadaşlarını da çağır, yeni yıla kalabalık girelim 🎄",
    # abone çağrılı olanlar (5/18)
    "Yılbaşında karanlıkta kaldım evladım, {den} bir abone gelse ışıklar yanar! 😄🎄",
    "Yılbaşı dileğim belli evladım: yeni yıla 1000 aboneyle girmek! {il} {da} dileğime ortak olsun 🎄🔔",
    "Yeni yılda kapımı {il} çaldı, buyur evladım! Abone olursan yeni yılda da hep bir arada oluruz 🎁",
    "{den} gelen bu sıcak selamla yılbaşı şimdiden başladı! Bir abone de senden olsun, yeni yıl hediyem o olsun evladım 🎄",
    "Konum atıyorum evladım, {den} arkadaşlarını da topla gel! Gelirken abone olmayı unutma, kapıda soruyorum 😄🎄",
]
YILBASI_ABONE = [
    "Kapı çaldı, bir de baktım {den} abonemiz gelmiş! Yeni yıl sofrasına hoş geldin, desteğin için sağ ol evladım 🎄🧡",
    "{il} yazıldı, yılbaşı defterime not ettim! Abonemiz olduğun için yeni yıla gönlüm şen giriyor evladım 🎄🧡",
    "{den} yeni yıl selamı geldi! Aramızda olduğun için teşekkürler evladım ✨🧡",
    "{il} dedin, gönlüme yılbaşı ışığı yaktın! Desteğin için sağ ol evladım 🎄🧡",
    "Konum atıyorum evladım, {den} arkadaşlarını da topla gel! Abonemizsin, sana kapı hep açık 🎄🧡",
    "{il} geldiyse çaydanlığı bir daha dolduruyorum! Abonemiz olduğun için çayın benden evladım ☕🧡",
    "Yılbaşında çekirdek çıtlatmaya bekliyorum evladım, {il} {da} gelsin! Desteğin için sağ ol 🎄🧡",
]


# DEV OYUNU cevapları (26 Ara): birlik beraberlik + eğlenceli Hamiyet. Yalnız oyunun videolarında; seçim yanit.dev_cevabi.
# 'abone ol' ve 'çağır' geçen HERKES cümleleri yalnız yemek yazana gider (ötekine yemek hatırlatılır, cevapta tek çağrı olsun).
# {NIN} / {YE} = devin oturduğu bölgenin ekli adı; bölge bilinmiyorsa bu cümleler seçilmez.
BOLGE_EK = {   # sade ad: (-nin, -ye)
    'ege': ("Ege'nin", "Ege'ye"), 'marmara': ("Marmara'nın", "Marmara'ya"), 'akdeniz': ("Akdeniz'in", "Akdeniz'e"),
    'karadeniz': ("Karadeniz'in", "Karadeniz'e"), 'icanadolu': ("İç Anadolu'nun", "İç Anadolu'ya"),
    'doguanadolu': ("Doğu Anadolu'nun", "Doğu Anadolu'ya"),
    'guneydogu': ("Güneydoğu'nun", "Güneydoğu'ya"), 'guneydoguanadolu': ("Güneydoğu'nun", "Güneydoğu'ya"),
}
DEV_DESTEK = [   # başka bölgeden yazana
    "{NIN} derdi hepimizin derdi evladım! Dev bir bölgeye oturdu sandı, karşısında 81 ili buldu 😄❤",
    "Komşunun damına dev konmuş, sen durur musun hiç! Yüreğine sağlık evladım 💪",
    "Yol uzun ama gönül yakın evladım. Desteğin {YE} çaydan önce vardı ☕😄",
    "Dev haritaya bakıp \"burası kaç kişi?\" diye sormuş. Hepimiz dedim evladım! 😄",
    "Biz böyleyiz evladım, birimizin kapısı çalınsa hepimiz terlikle koşarız 🩴❤",
    "Uzaktan bir el uzandı, {NIN} yüzü güldü. O el senin elin evladım 🤝",
]
DEV_EV = [   # devin oturduğu bölgeden yazana
    "Dayan evladım, arkanda koca Türkiye var! Dev horlasın, biz geliyoruz 😄💪",
    "Yalnız değilsin evladım, 81 il pijamasıyla yola çıktı! 😄❤",
    "Sen kapıyı aç, çayı koy evladım. Gerisini hep beraber hallederiz ☕💪",
    "Ev sahibi sensin, misafir çağırmadan geldi! Merak etme evladım, onu el birliğiyle uğurlarız 😄",
]
DEV_YEMEK = [
    "Bir tabak senden, bir tabak komşudan. Dev bu sofranın altından kalkamaz evladım! 😄",
    "Bizim sofrada herkese yer var evladım, bir tek o horlayan deve yok! 😄❤",
    "Tencereler birleşti, kapaklar davul oldu evladım! Bu gürültüye dev mi dayanır 🥁😄",
    "Tarifler ayrı, sofra bir evladım. Attığın yemek tam isabet! 🎯❤",
    "Eline sağlık evladım! Her ilden bir kaşık gelince dev kemerini gevşetti bile 😄",
    "Sen attın, 81 il \"afiyet olsun\" dedi evladım! 😄💪",
]
DEV_HERKES = [
    "Damlaya damlaya göl olur, yorum yorum dev kaçar evladım! 😄💪",
    "O dev kocaman ama biz kalabalığız evladım. Üstelik hepimiz inatçıyız! 😄❤",
    "Bir elin nesi var, 81 ilin sesi var evladım! 👏😄",
    "Devin boyu uzun olabilir, bizim gönlümüz daha geniş evladım ❤",
    "Tek yürek olduk mu dev yastığını alır gider evladım! 😄💪",
    "Türkiye bir aile evladım, sen de bugün sofraya omuz verdin. Ablan gurur duydu ❤",
    "Omuz omuza verdik, dev yatağında ters döndü evladım! Abone ol da kaçışını birlikte izleyelim 😄🔔",   # abone olana gitmez
    "Bir kişi daha, bir ses daha evladım! Arkadaşını da çağır, dev kalabalıktan hiç hoşlanmıyor 😄❤",
]
DEV_HATIRLAT = [   # il yazıp yemek yazmayana, cevabın sonuna sırayla
    "Bir de listeden yemek seç, tabağın boş gitmesin 🍲",
    "Yanına bir yemek de yaz, sofra tamam olsun 🍲",
    "Şimdi bir de yemek yaz, deve ne ikram edeceğiz? 😄",
    "Listeden bir yemek de yaz, tencereyi ocağa koyayım 🍲",
]
