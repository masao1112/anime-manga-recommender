# Kết quả chạy trên máy hiện tại

Ngày chạy: 2026-11-25. File thô: [CooperUnion Anime Recommendations Database](https://www.kaggle.com/datasets/CooperUnion/anime-recommendations-database), `rating.csv` (CC0, dữ liệu công bố 2016). Metadata: cache `andreuvallhernndez/myanimelist` bản 8 trên máy.

## Dữ liệu

- Catalog: **24.985 anime + 64.833 manga**. Synopsis hiện có ở 20.492 anime và 44.910 manga.
- Benchmark dùng 5% người dùng được lấy bằng hash ID, giữ lịch sử của từng người. Sau khi chọn rating ≥7 và khớp ID catalog: **207.479 tương tác train + 53.370 tương tác test**. Báo metric trung bình trên **100 người dùng** được chọn ngẫu nhiên với seed 42 từ nhóm đủ điều kiện.
- Chia 80/20 ngẫu nhiên theo từng người dùng; người dùng có dưới 3 positive chỉ ở train. Ứng viên là các anime có trong file rating, trừ tác phẩm người dùng đã thích ở train. Popularity chỉ tính từ train.

## Top 10 anime

| Phương pháp | Recall@10 | NDCG@10 | Hit Rate@10 | Catalog coverage@10 |
|---|---:|---:|---:|---:|
| Popularity | 0,0660 | 0,1405 | 0,55 | 0,0045 |
| Content TF-IDF | 0,0538 | 0,0513 | 0,33 | 0,0595 |
| Content LSA | 0,0333 | 0,0398 | 0,23 | 0,0623 |
| **Collaborative item-kNN** | **0,1985** | **0,3002** | 0,80 | 0,0319 |
| Collaborative implicit ALS | 0,1705 | 0,2687 | **0,82** | 0,0471 |
| Hybrid (trọng số ban đầu) | 0,1686 | 0,2384 | 0,75 | 0,0511 |

**Nhận xét:** item-kNN dẫn đầu trên cả Recall@10 và NDCG@10 trong phép thử này; Recall cao khoảng 3 lần popularity. Hybrid hiện tại kém item-kNN, nên cần điều chỉnh trọng số trên tập validation trước khi dùng làm mặc định cho anime đã có lịch sử. TF-IDF/LSA vẫn hữu ích cho tác phẩm mới, manga và gợi ý chéo loại khi thiếu tương tác, nhưng chất lượng cá nhân hóa anime của chúng thấp hơn trên benchmark này.

## Giới hạn phép thử

- Đây là benchmark **anime→anime**. Không có lịch sử người dùng–manga trong dữ liệu đã tải, vì thế chưa có Recall/NDCG đáng tin cho manga hoặc anime↔manga.
- Snapshot metadata mới hơn rating 2016; synopsis, genre và điểm catalog có thể đã thay đổi sau thời điểm rating. Popularity benchmark tránh dùng điểm catalog, nhưng content/hybrid vẫn có khả năng rò rỉ thông tin theo thời gian.
- Holdout ngẫu nhiên không mô phỏng việc đề xuất tác phẩm tương lai; rating quan sát được phản ánh tác phẩm người dùng từng thấy. Các mục chưa chấm là **không rõ**, không phải nhãn không thích.
- Thời gian mỗi phương pháp trong JSON gồm cả lần xây chỉ mục đầu tiên, nên không so sánh trực tiếp như latency đã warm.

Số liệu đầy đủ và thông số chạy nằm trong [`reports/benchmark.json`](reports/benchmark.json). `reports/catalog_audit.json` là thống kê metadata và ví dụ gợi ý, không phải metric relevance.
