# Muse 1.26.109

- Mẹo Mộc: sửa lỗi «Unable to allocate … _ArrayMemoryError» khi dựng. Số tiến trình vẽ tự chọn theo RAM còn trống (mỗi tiến trình tính 1 GB, chừa 2 GB cho app và Chatterbox, tối đa 12).
- Nếu máy vẫn hết RAM giữa chừng, tool tự vẽ tiếp với một nửa số tiến trình. Các khúc đã vẽ xong được giữ lại, không vẽ lại.
