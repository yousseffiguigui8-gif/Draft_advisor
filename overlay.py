import sys
import json
import requests
from PyQt5 import QtWidgets, QtCore, QtGui

class SSEListener(QtCore.QThread):
    # Signal that emits the raw advice text or live event whenever we receive an update from the backend
    advice_received = QtCore.pyqtSignal(str)
    live_event_received = QtCore.pyqtSignal(str, str) # message, color

    def run(self):
        url = "http://127.0.0.1:8000/api/stream"
        
        # We need a resilient reconnect loop because the web server might restart
        while True:
            try:
                # stream=True keeps the connection open
                response = requests.get(url, stream=True, timeout=10)
                
                if response.status_code == 200:
                    print("Overlay successfully connected to SSE Stream.")
                    for line in response.iter_lines():
                        if line:
                            decoded_line = line.decode('utf-8')
                            if decoded_line.startswith('data: '):
                                raw_data = decoded_line[6:]
                                try:
                                    payload = json.loads(raw_data)
                                    if payload.get("type") == "advice":
                                        # When the AI gives advice on an enemy, push it up to the GUI
                                        advice_text = payload.get("advice", "")
                                        threat = payload.get("threat_level", "Medium")
                                        enemy = payload.get("enemy_name", "Unknown")
                                        
                                        formatted = f"ENEMY: {enemy} (Threat: {threat})\n\n{advice_text}"
                                        self.advice_received.emit(formatted)
                                    elif payload.get("type") == "live_event":
                                        message = payload.get("message", "")
                                        color = payload.get("color", "Yellow")
                                        self.live_event_received.emit(message, color)
                                except json.JSONDecodeError:
                                    pass
            except Exception as e:
                # If the server is offline, just sleep and retry
                print("Lost connection to SSE stream. Retrying in 5 seconds...")
                self.sleep(5)

class DraftOverlay(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        
        # The Magic Flags: On Top, No Borders, Click-Through
        self.setWindowFlags(QtCore.Qt.WindowStaysOnTopHint | 
                            QtCore.Qt.FramelessWindowHint | 
                            QtCore.Qt.WindowTransparentForInput)
        
        # Make the background entirely invisible (so we only see the text/box we draw)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        
        # Position it in the top margin of your screen (adjust X/Y depending on your resolution)
        # Using a wide geometry to fit the 3 bullet points beautifully.
        self.setGeometry(50, 50, 700, 300)

        # The AI Advice Text Label
        self.label = QtWidgets.QLabel("AI ADVISOR: Waiting for an enemy lock-in...", self)
        
        # Style the HUD so it looks like a sci-fi overlay
        self.label.setStyleSheet("""
            QLabel {
                color: #00FFCC; 
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 16px; 
                font-weight: bold; 
                background-color: rgba(10, 15, 25, 200); 
                border: 2px solid rgba(0, 255, 204, 150);
                border-radius: 10px;
                padding: 15px;
            }
        """)
        
        # Enable word wrap so long AI responses don't run off the screen
        self.label.setWordWrap(True)
        
        # Layout to allow the label to expand and anchor
        layout = QtWidgets.QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label)
        self.setLayout(layout)

        # Start the background Thread
        self.listener = SSEListener()
        self.listener.advice_received.connect(self.update_advice)
        self.listener.live_event_received.connect(self.update_live_event)
        self.listener.start()

    @QtCore.pyqtSlot(str, str)
    def update_live_event(self, message, color):
        # We enforce strict colors to match Riot's sci-fi aesthetic
        hex_color = "#FFD700" # Default Yellow
        if color.lower() == "orange":
            hex_color = "#FFA500"
        
        self.label.setStyleSheet(f"""
            QLabel {{
                color: {hex_color}; 
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 16px; 
                font-weight: bold; 
                background-color: rgba(20, 10, 5, 200); 
                border: 2px solid {hex_color};
                border-radius: 10px;
                padding: 15px;
            }}
        """)
        self.label.setText(message)

    @QtCore.pyqtSlot(str)
    def update_advice(self, text):
        # Change the color based on the threat level
        if "(Threat: High)" in text:
             color = "#FF4444" # Red
        elif "(Threat: Extreme)" in text:
             color = "#FF00FF" # Purple
        elif "(Threat: Low)" in text:
             color = "#00FF00" # Green
        else:
             color = "#00FFCC" # Default Cyan
             
        self.label.setStyleSheet(f"""
            QLabel {{
                color: {color}; 
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 16px; 
                font-weight: bold; 
                background-color: rgba(10, 15, 25, 200); 
                border: 2px solid {color};
                border-radius: 10px;
                padding: 15px;
            }}
        """)
        self.label.setText(text)

if __name__ == '__main__':
    app = QtWidgets.QApplication(sys.argv)
    overlay = DraftOverlay()
    overlay.show()
    sys.exit(app.exec_())
