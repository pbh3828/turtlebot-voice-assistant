# 사람 인식 결과 한 명 (07 2.2)
float32 bearing         # rad, 로봇 정면 기준 (왼쪽 +)
float32 distance        # m, 라이다 측정. 측정값이 없으면 -1.0
float32 confidence      # 0.0 ~ 1.0
int32[4] box            # 이미지 픽셀 [x_min, y_min, x_max, y_max]
