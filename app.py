
#     app.run(host='0.0.0.0', port=5000, debug=True)
import os
import logging
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import google.generativeai as genai

app = Flask(__name__)
CORS(app)
logging.basicConfig(level=logging.INFO)

# 安定版の Gemini 1.5 Flash を使用 (無料枠が大きい)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-flash-latest')

# 会話履歴をメモリに保存（リロードで消えます）
chat_history = []

@app.route('/')
def index():
    global chat_history
    chat_history = [] # 履歴リセット
    return render_template('index.html')

@app.route('/talk', methods=['POST'])
def talk():
    try:
        # 1. 音声ファイルを受け取る
        if 'audio' not in request.files:
            return jsonify({"error": "No audio file"}), 400

        audio_file = request.files['audio']
        temp_path = "/tmp/input.webm"
        audio_file.save(temp_path)

        # 2. Geminiにアップロード
        uploaded_file = genai.upload_file(temp_path, mime_type="audio/webm")

        # 3. プロンプト作成（過去の履歴 + 今回の音声）
        system_prompt = """
        あなたは導入に慎重な顧客です。
        営業担当者の提案に対し、コストやセキュリティの観点から短い質問を投げかけてください。
        回答は「話し言葉」で、日本語で1〜2文で短く返してください。
        """
        
        # 履歴の構築
        messages = [{"role": "user", "parts": [system_prompt]}]
        for h in chat_history:
            messages.append(h)
        
        # 今回の音声を履歴に追加
        current_msg = {"role": "user", "parts": [uploaded_file]}
        messages.append(current_msg)

        # 4. 生成実行
        response = model.generate_content(messages)
        ai_text = response.text

        # 履歴を更新 (次回のために保存)
        # 注意: 音声ファイルを履歴に残すと重くなるので、簡易的にテキスト扱いとするか、
        # ここではシンプルに「会話が続いている」ことだけ保持します。
        chat_history.append({"role": "user", "parts": ["(音声入力)"]})
        chat_history.append({"role": "model", "parts": [ai_text]})

        return jsonify({"text": ai_text})

    except Exception as e:
        logging.error(f"Error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/feedback', methods=['POST'])
def feedback():
    try:
        # 会話履歴をもとに評価
        prompt = """
        これまでの営業担当者との会話履歴をもとに、営業トークを評価してください。
        Markdown形式で、良かった点、改善点、100点満点のスコアを出力してください。
        """
        # 簡易的にテキスト化した履歴を送る
        history_text = "\n".join([f"{h['role']}: {h['parts'][0]}" for h in chat_history])
        
        response = model.generate_content([prompt, history_text])
        return jsonify({"feedback": response.text})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)