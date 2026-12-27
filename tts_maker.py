import asyncio
import os
import sys
import traceback
import edge_tts
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class TTSWorker(QThread):
    finished_signal = pyqtSignal(str)
    error_signal = pyqtSignal(str)

    def __init__(self, text: str, voice: str, rate: str, pitch: str, output_path: str):
        super().__init__()
        self.text = text
        self.voice = voice
        self.rate = rate
        self.pitch = pitch
        self.output_path = output_path

    def run(self):
        try:
            asyncio.run(self._generate_audio())
            self.finished_signal.emit(self.output_path)
        except Exception as e:
            err_detail = f"{str(e)}\n\n{traceback.format_exc()}"
            self.error_signal.emit(err_detail)

    async def _generate_audio(self):
        communicate = edge_tts.Communicate(
            text=self.text,
            voice=self.voice,
            rate=self.rate,
            pitch=self.pitch,
        )
        await communicate.save(self.output_path)


class TTSMakerWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle("쇼츠 스타일 한국어 TTS 생성기")
        self.resize(560, 520)

        layout = QVBoxLayout()
        layout.setSpacing(12)

        # 1. 목소리 선택
        voice_layout = QHBoxLayout()
        voice_label = QLabel("목소리 선택:")
        voice_label.setFixedWidth(90)
        self.voice_combo = QComboBox()
        self.voice_combo.addItem("남성 - 인준 (차분한 쇼츠 내레이션 추천)", "ko-KR-InJoonNeural")
        self.voice_combo.addItem("남성 - 현수 (다국어/중저음 톤)", "ko-KR-HyunsuMultilingualNeural")
        self.voice_combo.addItem("여성 - 선히 (밝고 또렷한 톤)", "ko-KR-SunHiNeural")
        voice_layout.addWidget(voice_label)
        voice_layout.addWidget(self.voice_combo)
        layout.addLayout(voice_layout)

        # 2. 말하기 속도 조절
        rate_layout = QHBoxLayout()
        rate_title = QLabel("말하기 속도:")
        rate_title.setFixedWidth(90)
        self.rate_slider = QSlider(Qt.Orientation.Horizontal)
        self.rate_slider.setRange(-50, 100)
        self.rate_slider.setValue(15)  # 쇼츠 템포 기본값 +15%
        self.rate_value_label = QLabel("+15%")
        self.rate_value_label.setFixedWidth(50)
        self.rate_slider.valueChanged.connect(self.update_rate_label)

        rate_layout.addWidget(rate_title)
        rate_layout.addWidget(self.rate_slider)
        rate_layout.addWidget(self.rate_value_label)
        layout.addLayout(rate_layout)

        # 3. 목소리 높낮이(Pitch) 조절
        pitch_layout = QHBoxLayout()
        pitch_title = QLabel("음높이 조절:")
        pitch_title.setFixedWidth(90)
        self.pitch_slider = QSlider(Qt.Orientation.Horizontal)
        self.pitch_slider.setRange(-30, 30)
        self.pitch_slider.setValue(0)
        self.pitch_value_label = QLabel("+0Hz")
        self.pitch_value_label.setFixedWidth(50)
        self.pitch_slider.valueChanged.connect(self.update_pitch_label)

        pitch_layout.addWidget(pitch_title)
        pitch_layout.addWidget(self.pitch_slider)
        pitch_layout.addWidget(self.pitch_value_label)
        layout.addLayout(pitch_layout)

        # 4. 대본 입력창
        script_label = QLabel("대본 입력 (줄바꿈이나 마침표로 호흡이 조절됩니다):")
        layout.addWidget(script_label)

        self.script_edit = QTextEdit()
        self.script_edit.setPlaceholderText(
            "여기에 변환할 대본을 입력하세요.\n예시:\n이 마을에서는 이장님이 태민임.\n이장님은 한 음식에 꽂히면 한 달간 그 음식만 먹음."
        )
        layout.addWidget(self.script_edit)

        # 5. 저장 경로 설정
        path_layout = QHBoxLayout()
        path_label = QLabel("저장 위치:")
        path_label.setFixedWidth(90)
        self.path_edit = QLineEdit()
        default_path = os.path.join(os.getcwd(), "output_tts.mp3")
        self.path_edit.setText(default_path)

        browse_btn = QPushButton("찾아보기...")
        browse_btn.clicked.connect(self.select_output_file)

        path_layout.addWidget(path_label)
        path_layout.addWidget(self.path_edit)
        path_layout.addWidget(browse_btn)
        layout.addLayout(path_layout)

        # 6. 변환 실행 버튼 및 상태 표시
        self.generate_btn = QPushButton("MP3 파일 생성하기")
        self.generate_btn.setFixedHeight(44)
        self.generate_btn.setStyleSheet(
            "font-size: 15px; font-weight: bold; background-color: #2b579a; color: white; border-radius: 6px;"
        )
        self.generate_btn.clicked.connect(self.start_tts)
        layout.addWidget(self.generate_btn)

        self.status_label = QLabel("대기 중")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        self.setLayout(layout)

    def update_rate_label(self, value: int):
        sign = "+" if value >= 0 else ""
        self.rate_value_label.setText(f"{sign}{value}%")

    def update_pitch_label(self, value: int):
        sign = "+" if value >= 0 else ""
        self.pitch_value_label.setText(f"{sign}{value}Hz")

    def select_output_file(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "MP3 저장 위치 선택",
            self.path_edit.text(),
            "MP3 오디오 파일 (*.mp3)",
        )
        if file_path:
            if not file_path.lower().endswith(".mp3"):
                file_path += ".mp3"
            self.path_edit.setText(file_path)

    def start_tts(self):
        text = self.script_edit.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "입력 오류", "변환할 대본을 먼저 입력해 주세요.")
            return

        output_path = self.path_edit.text().strip()
        if not output_path:
            QMessageBox.warning(self, "경로 오류", "MP3 파일을 저장할 경로를 지정해 주세요.")
            return

        voice = self.voice_combo.currentData()
        rate_val = self.rate_slider.value()
        pitch_val = self.pitch_slider.value()

        rate_str = f"{'+' if rate_val >= 0 else ''}{rate_val}%"
        pitch_str = f"{'+' if pitch_val >= 0 else ''}{pitch_val}Hz"

        self.generate_btn.setEnabled(False)
        self.status_label.setText("음성 합성 중... 잠시만 기다려 주세요.")

        self.worker = TTSWorker(text, voice, rate_str, pitch_str, output_path)
        self.worker.finished_signal.connect(self.on_tts_finished)
        self.worker.error_signal.connect(self.on_tts_error)
        self.worker.start()

    def on_tts_finished(self, saved_path: str):
        self.generate_btn.setEnabled(True)
        self.status_label.setText(f"생성 완료: {os.path.basename(saved_path)}")
        QMessageBox.information(
            self,
            "변환 완료",
            f"MP3 파일이 성공적으로 생성되었습니다.\n\n저장 경로:\n{saved_path}",
        )

    def on_tts_error(self, error_msg: str):
        self.generate_btn.setEnabled(True)
        self.status_label.setText("오류 발생")
        QMessageBox.critical(
            self,
            "TTS 생성 실패",
            f"음성 변환 중 오류가 발생했습니다.\n인터넷 연결 상태를 확인해 주세요.\n\n상세 내용:\n{error_msg}",
        )


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TTSMakerWindow()
    window.show()
    sys.exit(app.exec())