# Anime & Manga Recommender

Ứng dụng Streamlit chạy trên CPU với metadata anime/manga đã có trên máy. Không cần GPU hay dịch vụ bên ngoài để dùng popularity, TF-IDF, LSA, dò trùng tên giữa anime–manga và hybrid. File rating MAL dùng cho thử nghiệm được đặt tại `data/rating.csv`; dữ liệu này là [CooperUnion/anime-recommendations-database](https://www.kaggle.com/datasets/CooperUnion/anime-recommendations-database) (CC0, cập nhật 2016), khác với bộ `azathoth42/myanimelist` đã thảo luận.

## Chạy trên máy hiện tại

Môi trường Python mặc định đã có `pandas`, `numpy`, `scipy`, `scikit-learn`, `joblib` và `streamlit`. Chạy từ thư mục gốc `MangaScraper`:

```bash
python anime_manga_recommender/cli.py audit
python -m streamlit run anime_manga_recommender/app.py
```

Mở địa chỉ localhost do Streamlit in ra. Mặc định chương trình đọc:

```text
~/.cache/kagglehub/datasets/andreuvallhernndez/myanimelist/versions/8/anime.csv
~/.cache/kagglehub/datasets/andreuvallhernndez/myanimelist/versions/8/manga.csv
```

Để dùng snapshot khác, đặt `MANGA_REC_DATA_DIR` trỏ tới thư mục có `anime.csv` và `manga.csv`, hoặc nhập đường dẫn trong sidebar. Nếu cache không còn, ứng dụng có thể dùng `data_/anime_modifiedv1` cho **anime**, nhưng không có manga để gợi ý chéo miền. `audit` tạo `models/catalog_index.joblib`; các lần mở app sau sẽ nạp chỉ mục này nếu nguồn dữ liệu chưa thay đổi.

## Phương pháp đã triển khai

| Phương pháp | Đầu vào | Ghi chú |
|---|---|---|
| Popularity | điểm cộng đồng và `scored_by` | Trung bình Bayesian theo loại tác phẩm; baseline khi chưa chọn tựa. |
| Content TF-IDF | synopsis, genre, theme, demographic | Ma trận sparse; không tạo ma trận tương đồng toàn catalog. |
| Content LSA | vector TF-IDF | SVD 48 chiều, CPU; tính ở lần dùng đầu tiên. Đây là embedding tuyến tính, **không phải BERT hoặc embedding ảnh**. |
| Quan hệ trùng tên | tên anime và manga sau chuẩn hóa | Heuristic tìm cặp có khả năng liên quan; chưa xác minh chuyển thể chính thức. |
| Collaborative item-kNN | điểm người dùng–anime ≥ ngưỡng | Cosine theo người dùng thích; chỉ cho anime có trong bảng tương tác. |
| Collaborative implicit ALS | cùng bảng tương tác | ALS CPU với ma trận thưa, mặc định 16 chiều/3 vòng. |
| Hybrid | TF-IDF + trùng tên + item-kNN nếu có + popularity | Trọng số ban đầu 0,50/0,15/0,25/0,10; phương pháp thiếu dữ liệu được bỏ và chuẩn hóa lại. |

Các phương pháp gợi ý theo lịch sử nhận nhiều tựa và mức thích/không thích. Bảng collaborative hiện chỉ dùng tựa **thích** làm tương tác dương; đánh giá tiêu cực tác động tới content. Không coi một mục chưa chấm là dislike. Heuristic trùng tên chỉ ghi “cần kiểm tra quan hệ chuyển thể”.

## Bổ sung dữ liệu tương tác và benchmark

Truyền vào một CSV có cột user (`username` hoặc `user_id`), anime (`anime_id` hoặc `animeid`) và điểm (`my_score`, `myscore` hoặc `rating`). File kèm theo dùng `user_id,anime_id,rating`; điểm `-1` là chưa chấm và bị loại khi chọn positive. Bạn cũng có thể tải [bộ MAL của azathoth42](https://www.kaggle.com/datasets/azathoth42/myanimelist) theo điều khoản của nguồn và dùng `UserAnimeList.csv` hoặc bản đã làm sạch. Chương trình đọc theo từng chunk; `--user-sample` lấy mẫu người dùng ổn định trên toàn file, tránh lấy vài triệu dòng đầu.

```bash
OPENBLAS_NUM_THREADS=1 python anime_manga_recommender/cli.py train \
  --ratings anime_manga_recommender/data/rating.csv --user-sample 0.05
OPENBLAS_NUM_THREADS=1 python anime_manga_recommender/cli.py benchmark \
  --ratings anime_manga_recommender/data/rating.csv --user-sample 0.05 \
  --max-eval-users 200
```

Với CSV nhỏ, bỏ `--user-sample` để dùng tất cả người dùng. Lệnh `train` lưu `models/collaborative.joblib`; khởi động lại app để tải model. Lệnh `benchmark` lưu `reports/benchmark.json` và hiện bảng metric trong app. Các tùy chọn `--max-rows`, `--factors`, `--iterations` dành cho thử nhanh, nhưng giới hạn số dòng đầu có thể tạo sai lệch mẫu.

Benchmark chia ngẫu nhiên **theo từng người dùng**: giữ 20% tương tác có điểm ≥7 để test, dùng 80% còn lại làm lịch sử, seed cố định 42. Người dùng dưới 3 tương tác dương chỉ ở tập train. Tất cả mô hình cùng tập ứng viên anime xuất hiện trong file rating, loại các mục train đã xem. Popularity trong benchmark tính **chỉ từ tập train**. Báo Recall@10, NDCG@10, Hit Rate@10, catalog coverage, đa dạng genre/theme và thời gian. Đây là kiểm tra offline trên tương tác quan sát được; dữ liệu chưa tương tác không phải nhãn âm đã xác nhận. Metadata snapshot 2023 mới hơn file rating 2016, nên content/hybrid có thể chịu ảnh hưởng của thông tin xuất hiện sau thời điểm rating. Không dùng metric anime để kết luận chất lượng manga hoặc anime→manga.

`audit` chỉ đo độ phủ metadata và chạy gợi ý mẫu trên dữ liệu có sẵn; nó không tạo Recall/NDCG giả. BERT, mô hình ảnh bìa, LightFM và quan hệ chuyển thể đã xác minh cần thêm model/dữ liệu/phụ thuộc nên không được gắn nhãn là đã triển khai.

## Cài ở môi trường Python khác

```bash
python -m pip install -r anime_manga_recommender/requirements.txt
```

Tài liệu tham khảo về metric: [RecBole evaluation](https://recbole.io/docs/user_guide/config/evaluation_settings.html), [công thức metric](https://recbole.io/docs/recbole/recbole.evaluator.metrics.html).
