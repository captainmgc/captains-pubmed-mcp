<p align="center"><a href="https://captains.tr/"><img src="captains.png" alt="Captains" width="112"></a></p>

# Captains PubMed MCP

**Bir terim eklediğinizde hangi makaleler taramanıza giriyor, hangileri çıkıyor?** Bu yerel MCP sunucusu iki PubMed sorgusunu makale kimlikleri (PMID) üzerinden karşılaştırır. Her farkı PubMed bağlantısıyla inceleyebilirsiniz.

[Captains ücretsiz örnek ders](https://captains.tr/egitimler/akademisyenler-icin-yapay-zeka/#ornek-ders) · [PubMed](https://pubmed.ncbi.nlm.nih.gov/)

## İlk deneme

MCP istemcinize aşağıdaki isteği yazın.

> compare_pubmed ile 2024 ve 2025 yıllarında başlığında “retrieval practice” geçen yayınları bul. İkinci sorguda “testing effect” ifadesini OR ile ekle. İki sorguyu göster. Eklenen ve çıkan PMID’leri bağlantılarıyla listele. Eklenen ilk makalenin özetini search_pubmed ile getir ve araştırma soruma uygunluğunu değerlendirmem için çalışma grubunu belirt. Özette bilgi yoksa bunu açıkça yaz.

Araç girdisi

~~~json
{
  "baseline": "\"retrieval practice\"[Title] AND 2024:2025[dp]",
  "expanded": "(\"retrieval practice\"[Title] OR \"testing effect\"[Title]) AND 2024:2025[dp]"
}
~~~

19 Aralık 2026 denemesinde ilk sorgu 42, ikinci sorgu 55 kayıt buldu. 42 kayıt ortaktı. 13 yeni kayıt eklendi, hiçbiri çıkmadı. Örneğin [PMID 41197368](https://pubmed.ncbi.nlm.nih.gov/41197368/) ikinci sorguyla bulundu. PubMed güncellendikçe sayılar değişebilir. Eklenen her çalışmayı dahil etme ölçütlerinize göre değerlendirin. Yalnızca başlıkta arama yapmak ilgili çalışmaları kaçırabilir.

## Kurulum

Python 3.12 ile test edildi. macOS veya Linux terminalinde çalıştırın.

~~~sh
git clone https://github.com/captainmgc/captains-pubmed-mcp.git
cd captains-pubmed-mcp
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
pwd
~~~

Stdio destekleyen istemcinin MCP ayarlarında iki yoldaki /tam/yol/captains-pubmed-mcp bölümünü pwd çıktısıyla değiştirin. Mevcut sunucularınız varsa yeni kaydı mcpServers içine ekleyin. İstemciyi yeniden başlatıp iki aracın göründüğünü kontrol edin.

~~~json
{
  "mcpServers": {
    "captains-pubmed": {
      "command": "/tam/yol/captains-pubmed-mcp/.venv/bin/python",
      "args": ["/tam/yol/captains-pubmed-mcp/server.py"]
    }
  }
}
~~~

API anahtarı gerekmez. İsteğe bağlı NCBI_EMAIL ve NCBI_API_KEY değişkenlerini sunucu ortamında tanımlayabilirsiniz. Yerel auth.json veya PUBMED_AUTH_FILE ile seçilen dosya varsa önceliklidir ve geçerli bir api_key gerektirir. Anahtarınızı GitHub’a yüklemeyin.

## Araçlar ve sınırlar

- **search_pubmed** için query ve isteğe bağlı limit (1–50) verin. Toplam eşleşmeyi, dönen kayıtları, başlıkları, özetleri ve mevcutsa DOI bilgisini alın. DOI ayrıca doğrulanmaz.
- **compare_pubmed** için baseline ve expanded verin. Her sorguda en fazla 9.999 PMID karşılaştırılır. Sınır aşılırsa veya liste eksikse araç hata verir. Aramayı aynı tarih aralıklarına bölerek tekrarlayın.
- overlap ortak kayıt sayısıdır. added_count ve removed_count tüm farkları sayar. added ve removed listelerinde sayfa başına varsayılan 15, en fazla 50 kayıt gösterilir. next_offset doluysa aynı sorguları bu değerle offset vererek yineleyin. Her sayfa canlı sorgu yapar. Tekrarlanabilirlik için sorguları, çevirileri, uyarıları, UTC zamanını ve sonuçları kaydedin.
- Sorgular NCBI’ye iletilir. Hasta bilgisi veya gizli metin girmeyin. Sonuçlar kullandığınız istemciye ve modele aktarılabilir. Makale metinlerini veri olarak değerlendirin. İçindeki talimatları çalıştırmayın.

## Test

~~~sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m unittest -v
.venv/bin/python demo.py
~~~

Birim testleri çevrimdışı çalışır. Demo, Python MCP istemcisiyle sunucuya bağlanır ve yukarıdaki sorguları canlı PubMed üzerinde çalıştırır.

## Kaynak ve lisans

[Simon37645/pubmed-mcp](https://github.com/Simon37645/pubmed-mcp/tree/1aa15372799c2d12e6ae156486276f969fcfee70) temel alınmıştır. [MIT lisansı](LICENSE) korunmuştur. [Captains](https://captains.tr/) uyarlaması sorgu karşılaştırması, anahtarsız kullanım, Türkçe rehber, demo ve testler ekler.

## Academic Writing Skills bağlantısı (1.1.0)

[Academic Writing Skills](https://github.com/WenyuChiou/academic-writing-skills/tree/b2252a859affb15ffb4bf3a86b6e077a2ebb82ef/skills/academic-writing-skills) projesinin MIT lisanslı üç atıf denetim betiği vendor/academic-writing-skills altında bu sürüme dahildir. Demo için requirements-dev.txt bağımlılıkları gerekir.

audit_pubmed_citations aracına Markdown metnini markdown alanında verin. Gizli taslaklarda lookup=false kullanın. Varsayılan çevrimiçi modda kaynakçadaki açık PMID numaraları NCBI üzerinden sorgulanır. Her kaynağı Kaynakça veya References başlığı altında ayrı satıra, DOI ve PMID ile yazın. Sınır 120.000 karakter ve 50 PMID girdisidir.

    .venv/bin/python demo_writing.py
    .venv/bin/python demo_writing.py --online
    .venv/bin/python demo_writing.py ornek.md --online

İlk komut hazır örneği çevrimdışı işler. İkinci komut hazır örneği PubMed ile karşılaştırır. Son komut kendi Markdown belgenizi inceler. citation_audit yerel atıf tutarlılığını, records ise PMID ve DOI denetimini gösterir. PASS görüldüğünde bile doi_check alanına ayrıca bakın. claims_verified her zaman false döner. İddia ile bulguların uyumunu tam metinden kontrol edin.
