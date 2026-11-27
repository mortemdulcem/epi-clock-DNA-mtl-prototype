# -*- coding: utf-8 -*-
"""
pytest yapılandırması.

Bu dizindeki paketler hem tek başına betik olarak hem pytest altında
çalışır. Betik olarak çalıştırıldıklarında modules dizinini kendileri
sys.path'e ekler; pytest altında bu dosya ekler.

Ağ erişimi gerektiren paketler varsayılan olarak toplanmaz. Bunun nedeni
şudur: o paketlerin denetimleri modül gövdesinde, içe aktarma sırasında
koşar, dolayısıyla bir pytest işareti yetmez; işaret yalnızca testi atlar,
içe aktarmayı değil. Toplamadan çıkarmak tek güvenilir yoldur.

Ağ testlerini de koşmak için:  EPICLOCK_AG_TESTLERI=1 pytest validation/

Dış servise bağlı bir testin kırmızı yanması kodda bir bozulma anlamına
gelmediği için CI bunları atlar.
"""
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODULLER = os.path.join(KOK, "modules")
# sys.path'in BASINA degil SONUNA ekliyoruz. Basa eklendiginde
# modules/statistics.py standart kutuphanenin statistics modulunu
# golgeliyor ve ucuncu parti paketlerin "from statistics import
# NormalDist" cagrisi ImportError veriyordu.
if MODULLER not in sys.path:
    sys.path.append(MODULLER)


# Ağ erişimi gerektiren, içe aktarma sırasında dışarıya çıkan paketler.
AG_GEREKTIREN = ["test_adli_degerlendirme.py"]

collect_ignore = ([] if os.environ.get("EPICLOCK_AG_TESTLERI")
                  else list(AG_GEREKTIREN))


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "network: dış servise (PubChem) erişim gerektirir")
