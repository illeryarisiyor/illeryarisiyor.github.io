"""Kullanıcı adını değiştiren kişinin eski oyu ikinci kez sayılmasın (26 Ara).

Kayıtlarda kişi = adın özeti. Kişi adını değiştirince platform eski yorumunu yeni adla verir ve aynı oy yeni kişi sanılır.
Kural: yorumun oy anahtarı kayıtta yoksa ve aynı platform + il + SANİYEDE kayıtlı, bu okumada ARTIK GÖRÜNMEYEN biri varsa
bu yorum onundur. Her eski ad bir kez kullanılır; aynı saniyede yazan iki gerçek kişi (ikisi de görünür) ayrı sayılır."""


def bul(yeni, eski, anahtar):
    """yeni: okunan il yorumları, eski: kayıtlar (platform, il, kisi, zaman). Ad değişikliği olan oy anahtarları kümesi."""
    var = {anahtar(r) for r in eski}
    gorunen = {(r['platform'], r['kisi']) for r in yeni}
    kayip = {}
    for r in eski:
        if (r['platform'], r['kisi']) not in gorunen:
            kayip.setdefault((r['platform'], r['il'], r['zaman'][:19]), set()).add(r['kisi'])
    degisen = set()
    for r in sorted(yeni, key=lambda r: (r['zaman'], r['kisi'])):
        k, s = anahtar(r), kayip.get((r['platform'], r['il'], r['zaman'][:19]))
        if s and k not in var and k not in degisen:
            s.discard(min(s)); degisen.add(k)
    return degisen
