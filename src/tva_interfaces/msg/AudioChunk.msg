# 16kHz, 16bit, 모노 PCM 조각 (07 2.1)
std_msgs/Header header      # stamp: 첫 샘플의 녹음 시각
uint32 sample_rate          # 16000
uint8 channels              # 1
int16[] data                # PCM 샘플
bool is_final               # 한 발화·대답의 마지막 조각이면 true
