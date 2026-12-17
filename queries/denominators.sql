SELECT 'r100k' AS slice, COUNT(DISTINCT page) AS pages FROM httparchive.crawl.pages WHERE date = '2026-12-01' AND client = 'mobile' AND is_root_page AND rank = 100000
UNION ALL SELECT CONCAT('10k_', client), COUNT(DISTINCT page) FROM httparchive.sample_data.pages_10k WHERE is_root_page GROUP BY client
