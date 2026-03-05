from flask import Flask, render_template, request, send_file
import threading
import services

app = Flask(__name__)

@app.route('/')
def dashboard():
    daily, monthly, yearly = services.get_totals()
    logs = services.get_logs()
    return render_template("admin.html",
                           daily=daily,
                           monthly=monthly,
                           yearly=yearly,
                           logs=logs)

@app.route('/create_transaction', methods=['POST'])
def create_transaction():
    services.send_total_to_terminal(
        request.form['item'],
        request.form['price']
    )
    return "Waiting for tap..."

@app.route('/export/excel')
def export_excel():
    return send_file(services.export_excel(), as_attachment=True)

@app.route('/export/pdf')
def export_pdf():
    return send_file(services.export_pdf(), as_attachment=True)

if __name__ == '__main__':
    t = threading.Thread(target=services.listen_serial)
    t.daemon = True
    t.start()
    app.run(debug=True)