"""
Project 4.2 — Smart Home ZeroC Ice Dashboard
Flask-based interactive dashboard (Streamlit-style UI)
Run: python smart_home_dashboard.py
Then open: http://localhost:5050
"""

import time, threading, json
from collections import deque
from flask import Flask, jsonify, request, render_template_string

app = Flask(__name__)

# ═══════════════════════════════════════════════════════════════════
# SIMULATED ICE LAYER
# ═══════════════════════════════════════════════════════════════════

class IceUserException(Exception):
    def __init__(self, reason): self.reason = reason
    def __str__(self): return f"{self.__class__.__name__}: {self.reason}"

class ValueOutOfRangeException(IceUserException): pass
class UnknownSettingException(IceUserException): pass
class UnsupportedCoffeeTypeException(IceUserException): pass
class UnsupportedMicrowaveModeException(IceUserException): pass
class ConnectionRefusedException(Exception): pass

class CoffeeMakerServant:
    interface = "ICoffeeMaker"
    def __init__(self, name, allowed, temp=90, vol=30):
        self.name = name
        self.device_type = "coffeeMaker"
        self.serial = f"CM-{name[:3].upper()}-001"
        self.temperature = temp
        self.min_temperature = 0
        self.max_temperature = 100
        self.volume = vol
        self.min_volume = 10
        self.max_volume = 500
        self.allowed_types = allowed
        self.last_coffee = "—"
        self.brew_count = 0

    def getDeviceData(self):
        return {
            "name": self.name,
            "deviceType": self.device_type,
            "serialNumber": self.serial,
            "temperature": str(self.temperature),
            "volume": str(self.volume),
            "allowedTypes": ", ".join(self.allowed_types),
        }

    def changeSettings(self, settings):
        for k, v in settings.items():
            if k == "temperature":
                t = int(v)
                if not (self.min_temperature <= t <= self.max_temperature):
                    raise ValueOutOfRangeException(
                        f"temperature {t} out of range [{self.min_temperature}, {self.max_temperature}]")
                self.temperature = t
            elif k == "volume":
                vol = int(v)
                if not (self.min_volume <= vol <= self.max_volume):
                    raise ValueOutOfRangeException(
                        f"volume {vol} out of range [{self.min_volume}, {self.max_volume}]")
                self.volume = vol
            else:
                raise UnknownSettingException(f"'{k}' is not a valid setting for {self.name}")

    def makeCoffee(self, coffee_type):
        if coffee_type not in self.allowed_types:
            raise UnsupportedCoffeeTypeException(
                f"{coffee_type} is not supported by {self.name}")
        time.sleep(0.3)
        self.last_coffee = coffee_type
        self.brew_count += 1
        return {"coffeeType": coffee_type,
                "temperature": self.temperature,
                "volume": self.volume}


class SuperCoffeeMakerServant(CoffeeMakerServant):
    interface = "ISuperCoffeeMaker"
    def makeCustomCoffeeOrder(self, orders):
        results = []
        for o in orders:
            results.append(self.makeCoffee(o["coffeeType"]))
        return results


class MicrowaveServant:
    interface = "IMicrowave"
    def __init__(self, name, allowed_modes, power=800):
        self.name = name
        self.device_type = "microwave"
        self.serial = f"MW-{name[:3].upper()}-001"
        self.power = power
        self.min_power = 100
        self.max_power = 1200
        self.use_sound = True
        self.allowed_modes = allowed_modes
        self.last_mode = "—"
        self.run_count = 0

    def getDeviceData(self):
        return {
            "name": self.name,
            "deviceType": self.device_type,
            "serialNumber": self.serial,
            "power": str(self.power),
            "useSound": str(self.use_sound),
            "allowedModes": ", ".join(self.allowed_modes),
        }

    def changeSettings(self, settings):
        for k, v in settings.items():
            if k == "power":
                pw = int(v)
                if not (self.min_power <= pw <= self.max_power):
                    raise ValueOutOfRangeException(
                        f"power {pw} out of range [{self.min_power}, {self.max_power}]")
                self.power = pw
            else:
                raise UnknownSettingException(f"'{k}' is not a valid setting")

    def microwave(self, mode):
        if mode not in self.allowed_modes:
            raise UnsupportedMicrowaveModeException(
                f"{mode} is not in allowedModes for {self.name}")
        time.sleep(0.2)
        self.last_mode = mode
        self.run_count += 1
        return f"Microwave running: {mode} at {self.power}W"

    def toggleUsingSound(self):
        self.use_sound = not self.use_sound
        return self.use_sound


class BulbulatorServant:
    interface = "IBulbulator"
    def __init__(self, name):
        self.name = name
        self.device_type = "bulbulator"
        self.serial = f"BUL-{name[:3].upper()}-001"
        self.bul_repeat_number = 5
        self.last_output = "—"
        self.bul_count = 0

    def getDeviceData(self):
        return {
            "name": self.name,
            "deviceType": self.device_type,
            "serialNumber": self.serial,
            "bulRepeatNumber": str(self.bul_repeat_number),
        }

    def changeSettings(self, settings):
        for k, v in settings.items():
            if k == "bulRepeatNumber":
                n = int(v)
                if not (1 <= n <= 20):
                    raise ValueOutOfRangeException(f"bulRepeatNumber {n} out of range [1, 20]")
                self.bul_repeat_number = n
            else:
                raise UnknownSettingException(f"'{k}' is not a valid setting")

    def bulbulbul(self):
        self.bul_count += 1
        out = ("bul " * self.bul_repeat_number).strip()
        self.last_output = out
        return out


# ── Build the adapter (server) ───────────────────────────────────────
ADAPTER_RUNNING = True
SERVANTS = {
    "coffeeMakers/basicCoffeeMaker":  CoffeeMakerServant(
        "basicCoffeeMaker", ["ESPRESSO","AMERICANO","CAPPUCCINO","LATTE"], 90, 30),
    "coffeeMakers/coldCoffeeMaker":   CoffeeMakerServant(
        "coldCoffeeMaker",
        ["ESPRESSO","AMERICANO","CAPPUCCINO","LATTE","COLDWATER","COLDMILK","COLDCOFFEE"],
        10, 200),
    "coffeeMakers/superCoffeeMaker":  SuperCoffeeMakerServant(
        "superCoffeeMaker",
        ["ESPRESSO","AMERICANO","CAPPUCCINO","LATTE","HOTWATER",
         "COLDWATER","HOTMILK","COLDMILK","COLDCOFFEE"], 70, 250),
    "microwaves/basicMicrowave1":     MicrowaveServant("basicMicrowave1", ["HEATUP"], 800),
    "microwaves/basicMicrowave2":     MicrowaveServant("basicMicrowave2", ["HEATUP"], 900),
    "microwaves/superMicrowave":      MicrowaveServant(
        "superMicrowave", ["HEATUP","KEEPWARM","DEFROST","GRILL"], 1000),
    "bulbulators/bulbulator1":        BulbulatorServant("bulbulator1"),
    "bulbulators/bulbulator2":        BulbulatorServant("bulbulator2"),
}

DEVICE_META = {
    "coffeeMakers/basicCoffeeMaker":  {"id":"basicCoffeeMaker","type":"coffee","label":"Basic Coffee Maker"},
    "coffeeMakers/coldCoffeeMaker":   {"id":"coldCoffeeMaker","type":"coffee","label":"Cold Coffee Maker"},
    "coffeeMakers/superCoffeeMaker":  {"id":"superCoffeeMaker","type":"super_coffee","label":"Super Coffee Maker"},
    "microwaves/basicMicrowave1":     {"id":"basicMicrowave1","type":"microwave","label":"Microwave 1 (Basic)"},
    "microwaves/basicMicrowave2":     {"id":"basicMicrowave2","type":"microwave","label":"Microwave 2 (Basic)"},
    "microwaves/superMicrowave":      {"id":"superMicrowave","type":"super_microwave","label":"Super Microwave"},
    "bulbulators/bulbulator1":        {"id":"bulbulator1","type":"bulbulator","label":"Bulbulator 1"},
    "bulbulators/bulbulator2":        {"id":"bulbulator2","type":"bulbulator","label":"Bulbulator 2"},
}

# Global event log
LOG = deque(maxlen=200)

def add_log(level, src, msg):
    LOG.appendleft({
        "time": time.strftime("%H:%M:%S"),
        "level": level,
        "src": src,
        "msg": msg
    })

def rpc_call(path, method, args_str):
    add_log("rpc", "Client", f"proxy.{method}({args_str}) → {path}")
    add_log("ice", "Ice", f"marshal → TCP localhost:10000 → unmarshal")


# ═══════════════════════════════════════════════════════════════════
# FLASK API ROUTES
# ═══════════════════════════════════════════════════════════════════

@app.route("/api/status")
def api_status():
    return jsonify({"running": ADAPTER_RUNNING, "host": "localhost", "port": 10000})

@app.route("/api/devices")
def api_devices():
    out = []
    for path, meta in DEVICE_META.items():
        s = SERVANTS[path]
        d = {"path": path, **meta, "data": s.getDeviceData()}
        if hasattr(s, "last_coffee"):  d["last_coffee"] = s.last_coffee; d["brew_count"] = s.brew_count
        if hasattr(s, "last_mode"):    d["last_mode"]   = s.last_mode;   d["run_count"]  = s.run_count
        if hasattr(s, "last_output"):  d["last_output"] = s.last_output; d["bul_count"]  = s.bul_count
        if hasattr(s, "use_sound"):    d["use_sound"]   = s.use_sound
        out.append(d)
    return jsonify(out)

@app.route("/api/log")
def api_log():
    return jsonify(list(LOG)[:60])

@app.route("/api/server", methods=["POST"])
def api_server():
    global ADAPTER_RUNNING
    action = request.json.get("action")
    if action == "stop":
        ADAPTER_RUNNING = False
        add_log("warn", "Ice", "Object Adapter STOPPED — ConnectionRefusedException will be raised")
    elif action == "start":
        ADAPTER_RUNNING = True
        add_log("info", "Ice", "Object Adapter STARTED — connections accepted on localhost:10000")
    return jsonify({"running": ADAPTER_RUNNING})

@app.route("/api/action", methods=["POST"])
def api_action():
    global ADAPTER_RUNNING
    if not ADAPTER_RUNNING:
        add_log("error", "Ice", "ConnectionRefusedException: connection to localhost:10000 refused")
        return jsonify({"ok": False, "error": "ConnectionRefusedException: server not running",
                        "exception": "ConnectionRefusedException"})
    data    = request.json
    path    = data.get("path")
    action  = data.get("action")
    params  = data.get("params", {})

    if path not in SERVANTS:
        return jsonify({"ok": False, "error": f"ObjectNotExistException: no servant for '{path}'"})

    servant = SERVANTS[path]
    try:
        if action == "getDeviceData":
            rpc_call(path, "getDeviceData", "")
            result = servant.getDeviceData()
            add_log("info", "Server", f"getDeviceData() → {len(result)} fields returned")
            add_log("ret",  "Client", f"DeviceData: {result}")
            return jsonify({"ok": True, "result": result, "type": "DeviceData"})

        elif action == "changeSettings":
            rpc_call(path, "changeSettings", str(params))
            servant.changeSettings(params)
            add_log("info", "Server", f"changeSettings applied: {params}")
            add_log("ret",  "Client", "void (idempotent) — settings updated")
            return jsonify({"ok": True, "result": "Settings updated successfully", "type": "void"})

        elif action == "makeCoffee":
            ct = params.get("coffeeType", "ESPRESSO")
            rpc_call(path, "makeCoffee", f"CoffeeType.{ct}")
            result = servant.makeCoffee(ct)
            msg = f"Coffee ready: {result['coffeeType'].lower()}, {result['temperature']}°C, {result['volume']}ml"
            add_log("info", "Server", f"makeCoffee({ct}) executed → {msg}")
            add_log("ret",  "Client", f"Coffee{{{result}}}")
            return jsonify({"ok": True, "result": msg, "type": "Coffee", "raw": result})

        elif action == "makeCustomCoffeeOrder":
            orders = params.get("orders", [])
            rpc_call(path, "makeCustomCoffeeOrder", f"{len(orders)} orders")
            results = servant.makeCustomCoffeeOrder(orders)
            lines = [f"{r['coffeeType'].lower()} {r['temperature']}°C {r['volume']}ml" for r in results]
            add_log("info", "Server", f"makeCustomCoffeeOrder → {len(results)} coffees brewed")
            add_log("ret",  "Client", f"Coffees[{len(results)}]: " + " | ".join(lines))
            return jsonify({"ok": True, "result": lines, "type": "Coffees[]", "raw": results})

        elif action == "microwave":
            mode = params.get("mode", "HEATUP")
            rpc_call(path, "microwave", f"MicrowaveMode.{mode}")
            result = servant.microwave(mode)
            add_log("info", "Server", f"microwave({mode}) → {result}")
            add_log("ret",  "Client", f'"{result}"')
            return jsonify({"ok": True, "result": result, "type": "string"})

        elif action == "toggleUsingSound":
            rpc_call(path, "toggleUsingSound", "")
            result = servant.toggleUsingSound()
            add_log("info", "Server", f"toggleUsingSound() → sound {'ON' if result else 'OFF'}")
            add_log("ret",  "Client", "void")
            return jsonify({"ok": True, "result": f"Sound {'ON' if result else 'OFF'}", "type": "void"})

        elif action == "bulbulbul":
            rpc_call(path, "bulbulbul", "")
            result = servant.bulbulbul()
            add_log("info", "Server", f"bulbulbul() → \"{result}\"")
            add_log("ret",  "Client", f'"{result}"')
            return jsonify({"ok": True, "result": result, "type": "string"})

        else:
            return jsonify({"ok": False, "error": f"Unknown action: {action}"})

    except (ValueOutOfRangeException, UnknownSettingException,
            UnsupportedCoffeeTypeException, UnsupportedMicrowaveModeException) as e:
        add_log("error", "Ice", f"UserException propagated → {e}")
        add_log("error", "Client", f"Caught {e.__class__.__name__}: {e.reason}")
        return jsonify({"ok": False, "error": str(e),
                        "exception": e.__class__.__name__, "reason": e.reason})


# ═══════════════════════════════════════════════════════════════════
# HTML DASHBOARD
# ═══════════════════════════════════════════════════════════════════

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Smart Home — ZeroC Ice Dashboard</title>
<style>
  :root{
    --bg:#0F1117; --surface:#1C1F2A; --surface2:#252836; --border:#2E3347;
    --text:#FAFAFA; --muted:#8B90A0; --blue:#4F8EF7; --green:#3ECF8E;
    --amber:#F7B955; --red:#F76F6F; --teal:#38BDF8; --purple:#A78BFA;
    --pink:#F472B6; --sidebar:#161822; --radius:10px;
  }
  *{box-sizing:border-box;margin:0;padding:0}
  body{background:var(--bg);color:var(--text);font-family:'Segoe UI',system-ui,sans-serif;
       font-size:14px;display:flex;min-height:100vh}
  /* SIDEBAR */
  #sidebar{width:230px;min-height:100vh;background:var(--sidebar);
           border-right:1px solid var(--border);display:flex;flex-direction:column;
           padding:0;flex-shrink:0}
  .sb-logo{padding:20px 18px 16px;border-bottom:1px solid var(--border)}
  .sb-logo h1{font-size:15px;font-weight:600;color:var(--text);line-height:1.3}
  .sb-logo p{font-size:11px;color:var(--muted);margin-top:3px}
  .sb-section{padding:12px 10px 4px;font-size:10px;font-weight:600;
              color:var(--muted);text-transform:uppercase;letter-spacing:.08em}
  .sb-item{display:flex;align-items:center;gap:10px;padding:9px 14px;
           border-radius:7px;margin:1px 6px;cursor:pointer;font-size:13px;
           color:var(--muted);transition:.15s}
  .sb-item:hover{background:var(--surface2);color:var(--text)}
  .sb-item.active{background:rgba(79,142,247,.15);color:var(--blue)}
  .sb-dot{width:8px;height:8px;border-radius:50%;flex-shrink:0}
  .sb-footer{margin-top:auto;padding:14px;border-top:1px solid var(--border)}
  .conn-badge{display:flex;align-items:center;gap:7px;font-size:12px;
              padding:8px 12px;border-radius:7px;background:var(--surface2)}
  /* MAIN */
  #main{flex:1;display:flex;flex-direction:column;min-width:0;overflow:hidden}
  #topbar{background:var(--surface);border-bottom:1px solid var(--border);
          padding:12px 24px;display:flex;align-items:center;justify-content:space-between}
  #topbar h2{font-size:16px;font-weight:600}
  #topbar .tabs{display:flex;gap:4px}
  .tab{padding:6px 16px;border-radius:7px;cursor:pointer;font-size:13px;
       color:var(--muted);transition:.15s;border:none;background:transparent}
  .tab:hover{background:var(--surface2);color:var(--text)}
  .tab.active{background:rgba(79,142,247,.18);color:var(--blue);font-weight:500}
  #content{flex:1;padding:20px 24px;overflow-y:auto}
  /* CARDS */
  .page{display:none}.page.active{display:block}
  .metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:20px}
  .metric{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);
          padding:14px 16px}
  .metric-label{font-size:11px;color:var(--muted);font-weight:500;text-transform:uppercase;
                letter-spacing:.06em;margin-bottom:6px}
  .metric-value{font-size:26px;font-weight:600;line-height:1}
  .metric-sub{font-size:11px;color:var(--muted);margin-top:4px}
  .device-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:14px}
  .device-card{background:var(--surface);border:1px solid var(--border);
               border-radius:var(--radius);overflow:hidden;transition:.15s}
  .device-card:hover{border-color:rgba(79,142,247,.4)}
  .dc-header{padding:14px 16px 10px;display:flex;align-items:center;
             justify-content:space-between;border-bottom:1px solid var(--border)}
  .dc-name{font-size:14px;font-weight:600}
  .dc-path{font-size:10px;color:var(--muted);font-family:monospace;margin-top:2px}
  .badge{display:inline-flex;align-items:center;gap:4px;font-size:11px;font-weight:500;
         padding:3px 9px;border-radius:99px}
  .b-coffee{background:rgba(247,185,85,.12);color:var(--amber)}
  .b-microwave{background:rgba(79,142,247,.12);color:var(--blue)}
  .b-bulbulator{background:rgba(167,139,250,.12);color:var(--purple)}
  .b-idle{background:rgba(139,144,160,.1);color:var(--muted)}
  .b-ok{background:rgba(62,207,142,.12);color:var(--green)}
  .b-err{background:rgba(247,111,111,.12);color:var(--red)}
  .dc-body{padding:12px 16px}
  .kv-row{display:flex;justify-content:space-between;align-items:center;
          padding:5px 0;border-bottom:1px solid var(--border);font-size:12px}
  .kv-row:last-child{border-bottom:none}
  .kv-key{color:var(--muted)}
  .kv-val{font-weight:500;font-family:monospace;font-size:12px}
  .dc-actions{padding:10px 16px 14px;display:flex;flex-wrap:wrap;gap:6px}
  /* CONTROLS */
  select,input[type=text],input[type=number]{
    background:var(--surface2);border:1px solid var(--border);border-radius:7px;
    color:var(--text);padding:7px 10px;font-size:13px;font-family:inherit;width:100%}
  select:focus,input:focus{outline:none;border-color:var(--blue)}
  .btn{padding:7px 14px;border-radius:7px;border:1px solid var(--border);
       background:var(--surface2);color:var(--text);cursor:pointer;font-size:12px;
       font-family:inherit;transition:.15s;white-space:nowrap}
  .btn:hover{background:var(--surface);border-color:rgba(79,142,247,.5)}
  .btn:active{transform:scale(.97)}
  .btn-blue{background:rgba(79,142,247,.15);border-color:rgba(79,142,247,.4);color:var(--blue)}
  .btn-green{background:rgba(62,207,142,.12);border-color:rgba(62,207,142,.4);color:var(--green)}
  .btn-red{background:rgba(247,111,111,.1);border-color:rgba(247,111,111,.3);color:var(--red)}
  .btn-amber{background:rgba(247,185,85,.1);border-color:rgba(247,185,85,.3);color:var(--amber)}
  /* LOG */
  .log-wrap{background:var(--surface);border:1px solid var(--border);
            border-radius:var(--radius);overflow:hidden}
  .log-header{padding:10px 16px;border-bottom:1px solid var(--border);display:flex;
              align-items:center;justify-content:space-between}
  .log-header span{font-size:12px;font-weight:600;color:var(--muted);
                   text-transform:uppercase;letter-spacing:.06em}
  #log-box{height:320px;overflow-y:auto;padding:8px 0;font-family:monospace;font-size:12px}
  .log-row{display:grid;grid-template-columns:70px 60px 80px 1fr;
           gap:10px;padding:3px 16px;line-height:1.6}
  .log-row:hover{background:var(--surface2)}
  .log-time{color:var(--muted)}
  .log-rpc{color:var(--teal)}
  .log-ice{color:var(--amber)}
  .log-info{color:var(--green)}
  .log-ret{color:var(--purple)}
  .log-error{color:var(--red)}
  .log-warn{color:var(--amber)}
  .log-msg{color:var(--text);word-break:break-all}
  /* RPC TRACE */
  .trace-box{background:var(--surface);border:1px solid var(--border);
             border-radius:var(--radius);padding:16px 20px;margin-bottom:16px}
  .trace-title{font-size:11px;font-weight:600;color:var(--muted);
               text-transform:uppercase;letter-spacing:.06em;margin-bottom:12px}
  .trace-flow{display:flex;align-items:center;gap:0;font-family:monospace;font-size:13px}
  .trace-node{padding:8px 14px;border-radius:7px;font-weight:500}
  .tn-client{background:rgba(79,142,247,.15);color:var(--blue);border:1px solid rgba(79,142,247,.3)}
  .tn-ice{background:rgba(247,185,85,.1);color:var(--amber);border:1px solid rgba(247,185,85,.25);
          font-size:11px;padding:6px 10px}
  .tn-server{background:rgba(62,207,142,.1);color:var(--green);border:1px solid rgba(62,207,142,.25)}
  .trace-arrow{flex:1;height:1px;background:var(--border);position:relative;margin:0 4px}
  .trace-arrow::after{content:"";position:absolute;right:-1px;top:-4px;
    width:0;height:0;border-top:4px solid transparent;border-bottom:4px solid transparent;
    border-left:7px solid var(--border)}
  .trace-arrow-ret::after{left:-1px;right:auto;border-left:none;
    border-right:7px solid var(--border)}
  .trace-label{text-align:center;font-size:11px;color:var(--muted);
               font-family:monospace;margin-top:6px}
  /* RESULT */
  .result-box{border-radius:var(--radius);padding:12px 16px;margin-top:12px;font-size:13px;
              border:1px solid;display:none}
  .result-ok{background:rgba(62,207,142,.07);border-color:rgba(62,207,142,.3);color:var(--green)}
  .result-err{background:rgba(247,111,111,.07);border-color:rgba(247,111,111,.3);color:var(--red)}
  .result-label{font-size:10px;font-weight:600;text-transform:uppercase;
                letter-spacing:.06em;margin-bottom:5px;opacity:.7}
  /* CONTROL PANEL */
  .ctrl-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}
  .ctrl-card{background:var(--surface);border:1px solid var(--border);
             border-radius:var(--radius);padding:16px}
  .ctrl-card h3{font-size:13px;font-weight:600;margin-bottom:12px}
  .field{margin-bottom:10px}
  .field label{display:block;font-size:11px;color:var(--muted);margin-bottom:5px;
               font-weight:500;text-transform:uppercase;letter-spacing:.04em}
  /* NETWORK SIM */
  .net-grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px}
  /* SECTION HEADER */
  .sec-header{margin:0 0 14px;display:flex;align-items:center;justify-content:space-between}
  .sec-header h2{font-size:16px;font-weight:600}
  /* SCROLLBAR */
  ::-webkit-scrollbar{width:5px;height:5px}
  ::-webkit-scrollbar-track{background:transparent}
  ::-webkit-scrollbar-thumb{background:var(--border);border-radius:99px}
  /* EXCEPTION TAG */
  .exc-tag{display:inline-block;font-size:11px;font-weight:600;padding:2px 8px;
           border-radius:4px;background:rgba(247,111,111,.15);color:var(--red);
           font-family:monospace;margin-top:4px}
  /* IFace tag */
  .iface{font-family:monospace;font-size:11px;color:var(--teal)}
  /* slice type */
  .stype{font-family:monospace;font-size:11px;color:var(--purple)}
  /* animate */
  @keyframes fadeIn{from{opacity:0;transform:translateY(4px)}to{opacity:1;transform:none}}
  .fade-in{animation:fadeIn .25s ease}
  .pulse{animation:pulse 1.5s ease-in-out infinite}
  @keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
</style>
</head>
<body>

<!-- SIDEBAR -->
<div id="sidebar">
  <div class="sb-logo">
    <h1>Smart Home Control</h1>
    <p>ZeroC Ice Middleware</p>
  </div>
  <div class="sb-section">Navigation</div>
  <div class="sb-item active" onclick="showPage('dashboard',this)">
    <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></svg>
    Dashboard
  </div>
  <div class="sb-item" onclick="showPage('control',this)">
    <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.22 4.22l2.12 2.12M17.66 17.66l2.12 2.12M2 12h3M19 12h3M4.22 19.78l2.12-2.12M17.66 6.34l2.12-2.12"/></svg>
    Device Control
  </div>
  <div class="sb-item" onclick="showPage('rpc',this)">
    <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>
    RPC Inspector
  </div>
  <div class="sb-item" onclick="showPage('log',this)">
    <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
    Ice Log
  </div>
  <div class="sb-item" onclick="showPage('network',this)">
    <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><circle cx="12" cy="5" r="3"/><circle cx="5" cy="19" r="3"/><circle cx="19" cy="19" r="3"/><line x1="12" y1="8" x2="5" y2="16"/><line x1="12" y1="8" x2="19" y2="16"/></svg>
    Network Sim
  </div>
  <div class="sb-item" onclick="showPage('autodemo',this)" style="border:1px solid rgba(62,207,142,.25);margin:4px 6px;border-radius:7px">
    <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><polygon points="5 3 19 12 5 21 5 3"/></svg>
    Auto Demo
  </div>
  <div class="sb-footer">
    <div class="conn-badge">
      <div class="sb-dot pulse" id="conn-dot" style="background:var(--green)"></div>
      <span id="conn-text" style="font-size:12px">localhost:10000</span>
    </div>
  </div>
</div>

<!-- MAIN -->
<div id="main">
  <div id="topbar">
    <h2 id="page-title">Dashboard</h2>
    <div style="display:flex;align-items:center;gap:12px">
      <span style="font-size:12px;color:var(--muted)">Project 4.2 — ZeroC Ice Middleware</span>
      <button class="btn btn-blue" onclick="refreshAll()">Refresh</button>
    </div>
  </div>

  <div id="content">

    <!-- PAGE: DASHBOARD -->
    <div class="page active" id="page-dashboard">
      <div class="metrics" id="metrics-row">
        <div class="metric"><div class="metric-label">Total Devices</div>
          <div class="metric-value" id="m-total">8</div>
          <div class="metric-sub">registered servants</div></div>
        <div class="metric"><div class="metric-label">Server Status</div>
          <div class="metric-value" id="m-status" style="color:var(--green);font-size:18px">Running</div>
          <div class="metric-sub" id="m-status-sub">localhost:10000</div></div>
        <div class="metric"><div class="metric-label">Total RPC Calls</div>
          <div class="metric-value" id="m-calls">0</div>
          <div class="metric-sub">since startup</div></div>
        <div class="metric"><div class="metric-label">Log Entries</div>
          <div class="metric-value" id="m-logs">0</div>
          <div class="metric-sub">Ice middleware events</div></div>
      </div>
      <div class="sec-header"><h2>Registered Servants</h2>
        <span style="font-size:12px;color:var(--muted)">Object Adapter — tcp/udp :10000</span></div>
      <div class="device-grid" id="device-grid"></div>
    </div>

    <!-- PAGE: DEVICE CONTROL -->
    <div class="page" id="page-control">
      <div class="ctrl-grid">
        <div class="ctrl-card">
          <h3>Select Device</h3>
          <div class="field"><label>Device</label>
            <select id="ctrl-device" onchange="loadDeviceActions()"></select></div>
          <div class="field" id="ctrl-path-wrap" style="display:none">
            <label>Object Identity Path</label>
            <div style="font-family:monospace;font-size:12px;color:var(--teal);
                        padding:7px 10px;background:var(--surface2);border-radius:7px;
                        border:1px solid var(--border)" id="ctrl-path-disp"></div>
          </div>
          <div class="field" id="ctrl-iface-wrap" style="display:none">
            <label>Ice Interface</label>
            <div style="font-family:monospace;font-size:12px;color:var(--purple);
                        padding:7px 10px;background:var(--surface2);border-radius:7px;
                        border:1px solid var(--border)" id="ctrl-iface-disp"></div>
          </div>
        </div>
        <div class="ctrl-card">
          <h3>Action</h3>
          <div id="ctrl-actions"></div>
        </div>
      </div>
      <div id="ctrl-params" style="display:none">
        <div class="ctrl-card" style="margin-bottom:16px">
          <h3>Parameters</h3>
          <div id="ctrl-params-inner"></div>
          <div style="margin-top:12px">
            <button class="btn btn-green" onclick="executeAction()" id="exec-btn">Execute RPC call</button>
          </div>
        </div>
      </div>
      <div id="ctrl-trace" style="display:none">
        <div class="trace-box">
          <div class="trace-title">Ice RPC Trace</div>
          <div class="trace-flow">
            <div class="trace-node tn-client">client.py</div>
            <div class="trace-arrow"></div>
            <div class="trace-node tn-ice" id="trace-method">—</div>
            <div class="trace-arrow"></div>
            <div class="trace-node tn-server">Ice servant</div>
          </div>
          <div class="trace-label" id="trace-call">—</div>
          <div style="margin-top:10px" class="trace-flow">
            <div class="trace-node tn-client">client.py</div>
            <div class="trace-arrow trace-arrow-ret"></div>
            <div class="trace-node tn-ice" id="trace-ret-type">—</div>
            <div class="trace-arrow trace-arrow-ret"></div>
            <div class="trace-node tn-server">Ice servant</div>
          </div>
          <div class="trace-label" id="trace-ret-label">—</div>
        </div>
        <div class="result-box" id="ctrl-result"></div>
      </div>
    </div>

    <!-- PAGE: RPC INSPECTOR -->
    <div class="page" id="page-rpc">
      <div class="sec-header"><h2>RPC Inspector</h2></div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px">
        <div class="ctrl-card">
          <h3 style="margin-bottom:12px;font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em">Slice Interface Hierarchy</h3>
          <div style="font-family:monospace;font-size:12px;line-height:2;color:var(--text)">
            <div style="color:var(--teal)">IIoTDevice</div>
            <div style="padding-left:16px">├─ <span style="color:var(--blue)">ICoffeeMaker</span>
              <span style="color:var(--muted);font-size:11px"> extends IIoTDevice</span></div>
            <div style="padding-left:32px">└─ <span style="color:var(--purple)">ISuperCoffeeMaker</span>
              <span style="color:var(--muted);font-size:11px"> extends ICoffeeMaker</span></div>
            <div style="padding-left:16px">├─ <span style="color:var(--amber)">IMicrowave</span>
              <span style="color:var(--muted);font-size:11px"> extends IIoTDevice</span></div>
            <div style="padding-left:16px">└─ <span style="color:var(--green)">IBulbulator</span>
              <span style="color:var(--muted);font-size:11px"> extends IIoTDevice</span></div>
          </div>
        </div>
        <div class="ctrl-card">
          <h3 style="margin-bottom:12px;font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em">Slice Exceptions</h3>
          <div style="font-size:12px;line-height:2.2">
            <div><span class="exc-tag">ValueOutOfRangeException</span> <span style="color:var(--muted);font-size:11px">— changeSettings, makeCustomCoffeeOrder</span></div>
            <div><span class="exc-tag">UnknownSettingException</span> <span style="color:var(--muted);font-size:11px">— changeSettings</span></div>
            <div><span class="exc-tag">UnsupportedCoffeeTypeException</span> <span style="color:var(--muted);font-size:11px">— makeCoffee</span></div>
            <div><span class="exc-tag">UnsupportedMicrowaveModeException</span> <span style="color:var(--muted);font-size:11px">— microwave</span></div>
          </div>
        </div>
      </div>
      <div class="ctrl-card">
        <h3 style="margin-bottom:14px;font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em">Operations Reference</h3>
        <table style="width:100%;border-collapse:collapse;font-size:12px">
          <thead><tr style="border-bottom:1px solid var(--border)">
            <th style="text-align:left;padding:6px 10px;color:var(--muted);font-weight:500">Interface</th>
            <th style="text-align:left;padding:6px 10px;color:var(--muted);font-weight:500">Operation</th>
            <th style="text-align:left;padding:6px 10px;color:var(--muted);font-weight:500">Parameters</th>
            <th style="text-align:left;padding:6px 10px;color:var(--muted);font-weight:500">Returns</th>
            <th style="text-align:left;padding:6px 10px;color:var(--muted);font-weight:500">Throws</th>
          </tr></thead>
          <tbody id="ops-table"></tbody>
        </table>
      </div>
    </div>

    <!-- PAGE: LOG -->
    <div class="page" id="page-log">
      <div class="sec-header"><h2>Ice Middleware Log</h2>
        <div style="display:flex;gap:8px">
          <button class="btn" onclick="clearLog()">Clear</button>
          <button class="btn btn-blue" onclick="loadLog()">Refresh</button>
        </div>
      </div>
      <div class="log-wrap">
        <div class="log-header">
          <span>Live Log</span>
          <span id="log-count" style="font-size:11px;color:var(--muted)">0 entries</span>
        </div>
        <div id="log-box"></div>
      </div>
    </div>

    <!-- PAGE: NETWORK SIM -->
    <div class="page" id="page-network">
      <div class="sec-header"><h2>Network Simulation</h2></div>
      <div class="ctrl-card" style="margin-bottom:16px">
        <h3 style="margin-bottom:14px">Server Control</h3>
        <div class="net-grid">
          <div>
            <div class="field"><label>Current status</label>
              <div id="net-status" style="padding:9px 12px;border-radius:7px;
                border:1px solid rgba(62,207,142,.3);background:rgba(62,207,142,.07);
                color:var(--green);font-size:13px;font-weight:500">Running — localhost:10000</div></div>
            <div style="display:flex;gap:8px;margin-top:10px">
              <button class="btn btn-red" onclick="serverAction('stop')" style="flex:1">Stop server</button>
              <button class="btn btn-green" onclick="serverAction('start')" style="flex:1">Start server</button>
            </div>
          </div>
          <div>
            <div class="field"><label>Simulate exception</label>
              <select id="exc-type">
                <option>ValueOutOfRangeException</option>
                <option>UnsupportedCoffeeTypeException</option>
                <option>UnsupportedMicrowaveModeException</option>
                <option>UnknownSettingException</option>
              </select></div>
            <button class="btn btn-amber" onclick="simException()" style="margin-top:8px;width:100%">Throw exception</button>
          </div>
          <div>
            <div class="field"><label>Run reconnect loop</label>
              <div style="font-size:12px;color:var(--muted);margin-bottom:8px">
                Simulates utils.reconnect() adaptive backoff (28 retries, ~7.6s max)</div></div>
            <button class="btn" onclick="simReconnect()" style="width:100%">Simulate reconnect</button>
          </div>
        </div>
      </div>
      <div class="ctrl-card">
        <h3 style="margin-bottom:10px">Reconnect Backoff Reference</h3>
        <table style="width:100%;border-collapse:collapse;font-size:12px">
          <thead><tr style="border-bottom:1px solid var(--border)">
            <th style="text-align:left;padding:6px 10px;color:var(--muted);font-weight:500">Failed requests</th>
            <th style="text-align:left;padding:6px 10px;color:var(--muted);font-weight:500">Sleep interval</th>
            <th style="text-align:left;padding:6px 10px;color:var(--muted);font-weight:500">Behaviour</th>
          </tr></thead>
          <tbody>
            <tr style="border-bottom:1px solid var(--border)">
              <td style="padding:8px 10px;font-family:monospace">1 – 2</td>
              <td style="padding:8px 10px;color:var(--amber)">1.000 s</td>
              <td style="padding:8px 10px;color:var(--muted)">Slow start — server may be restarting</td></tr>
            <tr style="border-bottom:1px solid var(--border)">
              <td style="padding:8px 10px;font-family:monospace">3 – 6</td>
              <td style="padding:8px 10px;color:var(--amber)">0.500 s</td>
              <td style="padding:8px 10px;color:var(--muted)">Intermediate probing</td></tr>
            <tr style="border-bottom:1px solid var(--border)">
              <td style="padding:8px 10px;font-family:monospace">7 – 13</td>
              <td style="padding:8px 10px;color:var(--amber)">0.250 s</td>
              <td style="padding:8px 10px;color:var(--muted)">Faster polling</td></tr>
            <tr style="border-bottom:1px solid var(--border)">
              <td style="padding:8px 10px;font-family:monospace">14 – 28</td>
              <td style="padding:8px 10px;color:var(--amber)">0.125 s</td>
              <td style="padding:8px 10px;color:var(--muted)">Near-continuous — last effort</td></tr>
            <tr>
              <td style="padding:8px 10px;font-family:monospace">&ge; 29</td>
              <td style="padding:8px 10px;color:var(--red)">exit(1)</td>
              <td style="padding:8px 10px;color:var(--muted)">Terminal failure — abandons work</td></tr>
          </tbody>
        </table>
      </div>
    </div>


    <!-- PAGE: AUTO DEMO -->
    <div class="page" id="page-autodemo">
      <div class="sec-header">
        <h2>Auto Demo</h2>
        <div style="display:flex;gap:8px">
          <button class="btn btn-green" id="ad-start-btn" onclick="adStart()">Run demo</button>
          <button class="btn" id="ad-pause-btn" onclick="adTogglePause()" disabled>Pause</button>
          <button class="btn btn-red" id="ad-stop-btn" onclick="adStop()" disabled>Stop</button>
        </div>
      </div>

      <!-- Progress bar -->
      <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:16px;margin-bottom:16px">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
          <span style="font-size:13px;font-weight:500" id="ad-status-label">Ready — 25 scenarios</span>
          <span style="font-size:12px;color:var(--muted)" id="ad-step-label">0 / 25</span>
        </div>
        <div style="background:var(--surface2);border-radius:99px;height:6px;overflow:hidden">
          <div id="ad-progress-bar" style="height:100%;background:var(--green);border-radius:99px;width:0%;transition:width .5s ease"></div>
        </div>
        <!-- Current step commentary -->
        <div id="ad-commentary" style="margin-top:12px;font-size:13px;color:var(--muted);
             min-height:36px;line-height:1.6;padding:10px 14px;background:var(--surface2);
             border-radius:7px;border-left:3px solid var(--blue)">
          Click Run demo to start the automated walkthrough of all 25 Ice RPC scenarios.
        </div>
      </div>

      <!-- Two column layout: timeline left, live result right -->
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">

        <!-- Timeline -->
        <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);overflow:hidden">
          <div style="padding:10px 16px;border-bottom:1px solid var(--border);
               font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.06em">
            Scenario timeline
          </div>
          <div id="ad-timeline" style="height:480px;overflow-y:auto;padding:8px 0">
            <div id="ad-timeline-placeholder" style="padding:20px 16px;font-size:13px;color:var(--muted)">
              Scenarios will appear here as they run...
            </div>
          </div>
        </div>

        <!-- Live result panel -->
        <div style="display:flex;flex-direction:column;gap:12px">

          <!-- Current RPC trace -->
          <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:16px">
            <div style="font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;margin-bottom:12px">Live RPC trace</div>
            <div style="display:flex;align-items:center;gap:0;font-family:monospace;font-size:12px">
              <div id="ad-trace-client" style="padding:7px 12px;border-radius:7px;
                   background:rgba(79,142,247,.15);color:var(--blue);border:1px solid rgba(79,142,247,.3)">client.py</div>
              <div style="flex:1;height:1px;background:var(--border);position:relative">
                <div id="ad-trace-anim" style="position:absolute;top:-2px;left:0;width:0%;height:5px;
                     background:var(--blue);border-radius:99px;transition:width 1s linear;opacity:.6"></div>
              </div>
              <div id="ad-trace-method" style="padding:7px 10px;border-radius:7px;font-size:11px;
                   background:rgba(247,185,85,.1);color:var(--amber);border:1px solid rgba(247,185,85,.25)">—</div>
              <div style="flex:1;height:1px;background:var(--border)"></div>
              <div style="padding:7px 12px;border-radius:7px;
                   background:rgba(62,207,142,.1);color:var(--green);border:1px solid rgba(62,207,142,.25)">Ice servant</div>
            </div>
            <div id="ad-trace-call" style="margin-top:8px;font-size:11px;font-family:monospace;
                 color:var(--muted);text-align:center">—</div>
          </div>

          <!-- Result box -->
          <div id="ad-result-box" style="background:var(--surface);border:1px solid var(--border);
               border-radius:var(--radius);padding:16px;min-height:80px;flex:1">
            <div style="font-size:11px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;margin-bottom:8px">Result</div>
            <div id="ad-result-content" style="font-size:13px;color:var(--muted)">Waiting for first scenario...</div>
          </div>

          <!-- Stats -->
          <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px">
            <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:12px">
              <div style="font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;margin-bottom:4px">Successful</div>
              <div id="ad-stat-ok" style="font-size:22px;font-weight:600;color:var(--green)">0</div>
            </div>
            <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:12px">
              <div style="font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;margin-bottom:4px">Exceptions</div>
              <div id="ad-stat-err" style="font-size:22px;font-weight:600;color:var(--red)">0</div>
            </div>
            <div style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);padding:12px">
              <div style="font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em;margin-bottom:4px">RPC calls</div>
              <div id="ad-stat-rpc" style="font-size:22px;font-weight:600;color:var(--blue)">0</div>
            </div>
          </div>

        </div>
      </div>
    </div>

  </div><!-- /content -->
</div><!-- /main -->

<script>
const DEVICE_META = """ + json.dumps(DEVICE_META) + """;

const OPS = [
  {iface:"IIoTDevice",     op:"getDeviceData",          params:"—",                          ret:"DeviceData",       throws:"—"},
  {iface:"IIoTDevice",     op:"changeSettings",         params:"NewSettings (dict)",          ret:"void",             throws:"UnknownSettingException, ValueOutOfRangeException"},
  {iface:"ICoffeeMaker",   op:"makeCoffee",             params:"CoffeeType",                  ret:"Coffee",           throws:"UnsupportedCoffeeTypeException"},
  {iface:"ISuperCoffeeMaker",op:"makeCustomCoffeeOrder",params:"CoffeeOrder[]",               ret:"Coffees[]",        throws:"UnsupportedCoffeeTypeException, ValueOutOfRangeException"},
  {iface:"IMicrowave",     op:"microwave",              params:"MicrowaveMode",               ret:"string",           throws:"UnsupportedMicrowaveModeException"},
  {iface:"IMicrowave",     op:"toggleUsingSound",       params:"—",                           ret:"void",             throws:"—"},
  {iface:"IBulbulator",    op:"bulbulbul",              params:"—",                           ret:"string",           throws:"—"},
];

let currentDevice = null;
let currentAction = null;
let totalCalls = 0;

function showPage(id, el) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.sb-item').forEach(i => i.classList.remove('active'));
  document.getElementById('page-' + id).classList.add('active');
  if (el) el.classList.add('active');
  document.getElementById('page-title').textContent =
    {dashboard:'Dashboard',control:'Device Control',rpc:'RPC Inspector',
     log:'Ice Log',network:'Network Simulation',autodemo:'Auto Demo'}[id] || id;
  if (id === 'log') loadLog();
}

async function refreshAll() {
  await loadDevices();
  const s = await fetch('/api/status').then(r=>r.json());
  updateConnStatus(s.running);
}

function updateConnStatus(running) {
  const dot = document.getElementById('conn-dot');
  const txt = document.getElementById('conn-text');
  const ms  = document.getElementById('m-status');
  const mss = document.getElementById('m-status-sub');
  if (running) {
    dot.style.background = 'var(--green)'; dot.classList.add('pulse');
    txt.textContent = 'localhost:10000';
    if (ms) { ms.style.color='var(--green)'; ms.textContent='Running'; }
    if (mss) mss.textContent='localhost:10000';
  } else {
    dot.style.background = 'var(--red)'; dot.classList.remove('pulse');
    txt.textContent = 'Disconnected';
    if (ms) { ms.style.color='var(--red)'; ms.textContent='Stopped'; }
    if (mss) mss.textContent='Object Adapter down';
  }
}

async function loadDevices() {
  const devices = await fetch('/api/devices').then(r => r.json());
  const grid = document.getElementById('device-grid');
  grid.innerHTML = '';
  const sel = document.getElementById('ctrl-device');
  if (sel) { sel.innerHTML = ''; }
  let calls = 0;
  devices.forEach(d => {
    const s = d.data;
    const typeColor = d.type.includes('coffee') ? 'b-coffee' :
                      d.type.includes('microwave') ? 'b-microwave' : 'b-bulbulator';
    const iface = DEVICE_META[d.path] ? (
      d.type==='super_coffee' ? 'ISuperCoffeeMaker' :
      d.type.includes('coffee') ? 'ICoffeeMaker' :
      d.type.includes('microwave') ? 'IMicrowave' : 'IBulbulator') : '—';
    const kvs = Object.entries(s).map(([k,v]) =>
      `<div class="kv-row"><span class="kv-key">${k}</span><span class="kv-val">${v}</span></div>`
    ).join('');
    const extra = d.last_coffee ? `<div class="kv-row"><span class="kv-key">last brew</span><span class="kv-val" style="color:var(--amber)">${d.last_coffee}</span></div><div class="kv-row"><span class="kv-key">brew count</span><span class="kv-val">${d.brew_count}</span></div>` :
                  d.last_mode   ? `<div class="kv-row"><span class="kv-key">last mode</span><span class="kv-val" style="color:var(--blue)">${d.last_mode}</span></div><div class="kv-row"><span class="kv-key">run count</span><span class="kv-val">${d.run_count}</span></div>` :
                  d.last_output ? `<div class="kv-row"><span class="kv-key">last output</span><span class="kv-val" style="color:var(--purple)">${d.last_output}</span></div>` : '';
    const card = document.createElement('div');
    card.className = 'device-card fade-in';
    card.innerHTML = `
      <div class="dc-header">
        <div><div class="dc-name">${d.label}</div>
          <div class="dc-path">${d.path}</div></div>
        <span class="badge ${typeColor}">${iface}</span>
      </div>
      <div class="dc-body">${kvs}${extra}</div>
      <div class="dc-actions">
        <button class="btn btn-blue" onclick="quickAction('${d.path}','getDeviceData')">getDeviceData()</button>
        ${d.type.includes('coffee') ? `<button class="btn btn-amber" onclick="goControl('${d.path}')">makeCoffee()</button>` : ''}
        ${d.type.includes('microwave') ? `<button class="btn" onclick="quickAction('${d.path}','toggleUsingSound')">toggleSound()</button>` : ''}
        ${d.type==='bulbulator' ? `<button class="btn" onclick="quickAction('${d.path}','bulbulbul')">bulbulbul()</button>` : ''}
      </div>`;
    grid.appendChild(card);
    if (d.brew_count) calls += d.brew_count;
    if (d.run_count)  calls += d.run_count;
    if (d.bul_count)  calls += d.bul_count;
    if (sel) {
      const o = document.createElement('option');
      o.value = d.path; o.textContent = d.label + ' (' + d.path + ')';
      sel.appendChild(o);
    }
  });
  totalCalls = calls;
  document.getElementById('m-calls').textContent = calls;
  const logC = await fetch('/api/log').then(r=>r.json());
  document.getElementById('m-logs').textContent = logC.length;
}

async function quickAction(path, action) {
  const r = await fetch('/api/action', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({path, action, params:{}})
  }).then(r=>r.json());
  loadDevices();
  loadLog();
  if (r.ok) alert('Result: ' + (typeof r.result==='object' ? JSON.stringify(r.result) : r.result));
  else      alert('Error: ' + r.error);
}

function goControl(path) {
  showPage('control', document.querySelector('.sb-item:nth-child(4)'));
  document.querySelectorAll('.sb-item').forEach(i => i.classList.remove('active'));
  document.querySelectorAll('.sb-item')[1].classList.add('active');
  setTimeout(() => {
    const sel = document.getElementById('ctrl-device');
    if (sel) { sel.value = path; loadDeviceActions(); }
  }, 50);
}

function loadDeviceActions() {
  const sel = document.getElementById('ctrl-device');
  const path = sel.value;
  if (!path) return;
  currentDevice = path;
  const meta = DEVICE_META[path];
  document.getElementById('ctrl-path-wrap').style.display = 'block';
  document.getElementById('ctrl-iface-wrap').style.display = 'block';
  document.getElementById('ctrl-path-disp').textContent = path;
  const iface = meta.type==='super_coffee' ? 'ISuperCoffeeMaker' :
    meta.type.includes('coffee') ? 'ICoffeeMaker' :
    meta.type.includes('microwave') ? 'IMicrowave' : 'IBulbulator';
  document.getElementById('ctrl-iface-disp').textContent = iface + 'Prx';
  const acts = document.getElementById('ctrl-actions');
  const actions = ['getDeviceData', 'changeSettings'];
  if (meta.type.includes('coffee'))         actions.push('makeCoffee');
  if (meta.type === 'super_coffee')         actions.push('makeCustomCoffeeOrder');
  if (meta.type.includes('microwave'))      { actions.push('microwave'); actions.push('toggleUsingSound'); }
  if (meta.type === 'bulbulator')           actions.push('bulbulbul');
  acts.innerHTML = actions.map(a =>
    `<button class="btn" style="width:100%;margin-bottom:6px;text-align:left;font-family:monospace"
      onclick="selectAction('${a}')">${a}()</button>`).join('');
}

const COFFEE_TYPES = {
  coffee:['ESPRESSO','AMERICANO','CAPPUCCINO','LATTE'],
  cold_coffee:['ESPRESSO','AMERICANO','CAPPUCCINO','LATTE','COLDWATER','COLDMILK','COLDCOFFEE'],
  super_coffee:['ESPRESSO','AMERICANO','CAPPUCCINO','LATTE','HOTWATER','COLDWATER','HOTMILK','COLDMILK','COLDCOFFEE']
};
const MICRO_MODES = {microwave:['HEATUP'], super_microwave:['HEATUP','KEEPWARM','DEFROST','GRILL']};

function selectAction(action) {
  currentAction = action;
  document.querySelectorAll('#ctrl-actions .btn').forEach(b => {
    b.classList.toggle('btn-blue', b.textContent.trim() === action+'()');
  });
  const meta = DEVICE_META[currentDevice];
  const pWrap = document.getElementById('ctrl-params');
  const pInner = document.getElementById('ctrl-params-inner');
  document.getElementById('ctrl-trace').style.display = 'none';
  document.getElementById('ctrl-result').style.display = 'none';
  if (action === 'getDeviceData' || action === 'toggleUsingSound' || action === 'bulbulbul') {
    pWrap.style.display = 'block';
    pInner.innerHTML = `<div style="color:var(--muted);font-size:13px">No parameters — click Execute to call.</div>`;
  } else if (action === 'changeSettings') {
    const settings = meta.type.includes('coffee') ? ['temperature','volume'] :
                     meta.type.includes('microwave') ? ['power'] : ['bulRepeatNumber'];
    pWrap.style.display = 'block';
    pInner.innerHTML = settings.map(s =>
      `<div class="field"><label>${s}</label>
       <input type="number" id="param-${s}" placeholder="Enter value"></div>`).join('');
  } else if (action === 'makeCoffee') {
    const typeKey = meta.type;
    const types = COFFEE_TYPES[typeKey] || COFFEE_TYPES.coffee;
    pWrap.style.display = 'block';
    pInner.innerHTML = `<div class="field"><label>Coffee Type</label>
      <select id="param-coffeeType">${types.map(t=>`<option>${t}</option>`).join('')}</select></div>`;
  } else if (action === 'makeCustomCoffeeOrder') {
    const types = COFFEE_TYPES.super_coffee;
    pWrap.style.display = 'block';
    pInner.innerHTML = `
      <div id="order-list"></div>
      <button class="btn btn-blue" onclick="addOrder()" style="margin-bottom:8px">+ Add drink</button>
      <div id="order-rows"></div>`;
    addOrder();
  } else if (action === 'microwave') {
    const modes = MICRO_MODES[meta.type] || ['HEATUP'];
    pWrap.style.display = 'block';
    pInner.innerHTML = `<div class="field"><label>Microwave Mode</label>
      <select id="param-mode">${modes.map(m=>`<option>${m}</option>`).join('')}</select></div>`;
  } else {
    pWrap.style.display = 'none';
  }
}

let orderCount = 0;
function addOrder() {
  orderCount++;
  const types = COFFEE_TYPES.super_coffee;
  const div = document.createElement('div');
  div.id = 'order-' + orderCount;
  div.style.cssText = 'display:grid;grid-template-columns:1fr 1fr 1fr auto;gap:8px;margin-bottom:8px;align-items:end';
  div.innerHTML = `
    <div class="field" style="margin:0"><label>Type</label>
      <select class="order-type">${types.map(t=>`<option>${t}</option>`).join('')}</select></div>
    <div class="field" style="margin:0"><label>Temp (°C)</label>
      <input type="number" class="order-temp" value="90" style="width:100%"></div>
    <div class="field" style="margin:0"><label>Volume (ml)</label>
      <input type="number" class="order-vol" value="250" style="width:100%"></div>
    <button class="btn btn-red" onclick="this.parentElement.remove()" style="margin-bottom:1px">✕</button>`;
  document.getElementById('order-rows').appendChild(div);
}

async function executeAction() {
  const path = currentDevice;
  const action = currentAction;
  let params = {};
  if (action === 'changeSettings') {
    const meta = DEVICE_META[path];
    const keys = meta.type.includes('coffee') ? ['temperature','volume'] :
                 meta.type.includes('microwave') ? ['power'] : ['bulRepeatNumber'];
    keys.forEach(k => {
      const el = document.getElementById('param-' + k);
      if (el && el.value) params[k] = el.value;
    });
  } else if (action === 'makeCoffee') {
    params.coffeeType = document.getElementById('param-coffeeType').value;
  } else if (action === 'microwave') {
    params.mode = document.getElementById('param-mode').value;
  } else if (action === 'makeCustomCoffeeOrder') {
    const rows = document.querySelectorAll('#order-rows > div');
    params.orders = Array.from(rows).map(r => ({
      coffeeType: r.querySelector('.order-type').value,
      temperature: r.querySelector('.order-temp').value,
      volume: r.querySelector('.order-vol').value,
    }));
  }
  const btn = document.getElementById('exec-btn');
  btn.textContent = 'Calling...'; btn.disabled = true;
  const r = await fetch('/api/action', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({path, action, params})
  }).then(r=>r.json());
  btn.textContent = 'Execute RPC call'; btn.disabled = false;
  const traceDiv = document.getElementById('ctrl-trace');
  const resultBox = document.getElementById('ctrl-result');
  traceDiv.style.display = 'block';
  resultBox.style.display = 'block';
  document.getElementById('trace-method').textContent = action + '()';
  document.getElementById('trace-call').textContent = path + ' · ' + action + '(' + JSON.stringify(params) + ')';
  document.getElementById('trace-ret-type').textContent = r.ok ? (r.type || 'result') : r.exception || 'Exception';
  if (r.ok) {
    const val = Array.isArray(r.result) ? r.result.join(' | ') : r.result;
    document.getElementById('trace-ret-label').textContent = 'return: ' + val;
    resultBox.className = 'result-box result-ok';
    resultBox.innerHTML = `<div class="result-label">Result (${r.type})</div>${val}`;
  } else {
    document.getElementById('trace-ret-label').textContent = 'throws: ' + (r.exception || 'Error');
    resultBox.className = 'result-box result-err';
    resultBox.innerHTML = `<div class="result-label">Exception propagated via Ice</div>
      <span class="exc-tag">${r.exception||'Error'}</span><br>
      <span style="margin-top:6px;display:block">${r.reason || r.error}</span>`;
  }
  loadDevices(); loadLog();
}

async function loadLog() {
  const logs = await fetch('/api/log').then(r=>r.json());
  const box = document.getElementById('log-box');
  const CLASS = {rpc:'log-rpc',ice:'log-ice',info:'log-info',ret:'log-ret',
                 error:'log-error',warn:'log-warn'};
  box.innerHTML = logs.map(l =>
    `<div class="log-row">
      <span class="log-time">${l.time}</span>
      <span class="${CLASS[l.level]||'log-info'}">[${l.level.toUpperCase()}]</span>
      <span style="color:var(--muted)">[${l.src}]</span>
      <span class="log-msg">${l.msg}</span>
    </div>`).join('');
  document.getElementById('log-count').textContent = logs.length + ' entries';
}

function clearLog() {
  document.getElementById('log-box').innerHTML = '';
  document.getElementById('log-count').textContent = '0 entries';
}

async function serverAction(action) {
  const r = await fetch('/api/server', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({action})
  }).then(r=>r.json());
  updateConnStatus(r.running);
  const ns = document.getElementById('net-status');
  if (r.running) {
    ns.style.cssText = 'padding:9px 12px;border-radius:7px;border:1px solid rgba(62,207,142,.3);background:rgba(62,207,142,.07);color:var(--green);font-size:13px;font-weight:500';
    ns.textContent = 'Running — localhost:10000';
  } else {
    ns.style.cssText = 'padding:9px 12px;border-radius:7px;border:1px solid rgba(247,111,111,.3);background:rgba(247,111,111,.07);color:var(--red);font-size:13px;font-weight:500';
    ns.textContent = 'STOPPED — ConnectionRefusedException';
  }
  loadLog();
}

async function simException() {
  const exc = document.getElementById('exc-type').value;
  const paths = {
    'ValueOutOfRangeException': ['coffeeMakers/basicCoffeeMaker','changeSettings',{temperature:'999'}],
    'UnsupportedCoffeeTypeException': ['coffeeMakers/basicCoffeeMaker','makeCoffee',{coffeeType:'COLDCOFFEE'}],
    'UnsupportedMicrowaveModeException': ['microwaves/basicMicrowave1','microwave',{mode:'GRILL'}],
    'UnknownSettingException': ['coffeeMakers/basicCoffeeMaker','changeSettings',{badSetting:'x'}],
  };
  const [path, action, params] = paths[exc];
  const r = await fetch('/api/action', {
    method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({path, action, params})
  }).then(r=>r.json());
  loadLog();
  alert(!r.ok ? `Caught ${r.exception}: ${r.reason}` : 'No exception thrown');
}

let reconnecting = false;
async function simReconnect() {
  if (reconnecting) return;
  reconnecting = true;
  await serverAction('stop');
  const steps = [{n:1,delay:400,msg:'retry 1/28  · sleep 1.0s'},
                 {n:2,delay:400,msg:'retry 2/28  · sleep 1.0s'},
                 {n:5,delay:300,msg:'retry 5/28  · sleep 0.5s'},
                 {n:10,delay:200,msg:'retry 10/28 · sleep 0.25s'},
                 {n:20,delay:150,msg:'retry 20/28 · sleep 0.125s'},
                 {n:28,delay:150,msg:'retry 28/28 · sleep 0.125s'}];
  for (const s of steps) {
    await new Promise(r => setTimeout(r, s.delay));
    document.getElementById('conn-text').textContent = s.msg;
  }
  await serverAction('start');
  document.getElementById('conn-text').textContent = 'localhost:10000';
  reconnecting = false;
  alert('Problem solved, continuing previous work.');
  loadLog();
}

function buildOpsTable() {
  const tbody = document.getElementById('ops-table');
  if (!tbody) return;
  tbody.innerHTML = OPS.map((op,i) =>
    `<tr style="border-bottom:1px solid var(--border);${i%2?'background:rgba(255,255,255,.02)':''}">
      <td style="padding:8px 10px"><span class="iface">${op.iface}</span></td>
      <td style="padding:8px 10px;font-family:monospace;color:var(--text)">${op.op}</td>
      <td style="padding:8px 10px"><span class="stype">${op.params}</span></td>
      <td style="padding:8px 10px"><span class="stype">${op.ret}</span></td>
      <td style="padding:8px 10px;color:var(--red);font-size:11px">${op.throws}</td>
    </tr>`).join('');
}

buildOpsTable();
refreshAll();
setInterval(refreshAll, 8000);


// ── AUTO DEMO ─────────────────────────────────────────────────────
let adPollInterval = null;
let adLastStep = 0;

async function adStart() {
  await fetch('/api/autodemo/start', {method:'POST'});
  document.getElementById('ad-start-btn').disabled = true;
  document.getElementById('ad-pause-btn').disabled = false;
  document.getElementById('ad-stop-btn').disabled  = false;
  document.getElementById('ad-timeline-placeholder') &&
    (document.getElementById('ad-timeline-placeholder').remove());
  adLastStep = 0;
  adPollInterval = setInterval(adPoll, 800);
}

async function adTogglePause() {
  const btn = document.getElementById('ad-pause-btn');
  const isPaused = btn.textContent === 'Resume';
  const action = isPaused ? 'resume' : 'pause';
  const r = await fetch('/api/autodemo/pause',{method:'POST',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({action})}).then(r=>r.json());
  btn.textContent = r.paused ? 'Resume' : 'Pause';
  document.getElementById('ad-status-label').textContent = r.paused ? 'Paused' : 'Running...';
}

async function adStop() {
  clearInterval(adPollInterval);
  await fetch('/api/autodemo/stop', {method:'POST'});
  document.getElementById('ad-start-btn').disabled = false;
  document.getElementById('ad-pause-btn').disabled = true;
  document.getElementById('ad-stop-btn').disabled  = true;
  document.getElementById('ad-pause-btn').textContent = 'Pause';
  document.getElementById('ad-status-label').textContent = 'Stopped — click Run demo to restart';
}

async function adPoll() {
  const state = await fetch('/api/autodemo/state').then(r=>r.json());
  const pct = state.total > 0 ? Math.round((state.step / state.total) * 100) : 0;
  document.getElementById('ad-progress-bar').style.width = pct + '%';
  document.getElementById('ad-step-label').textContent = state.step + ' / ' + state.total;

  if (!state.running && state.step >= state.total && state.step > 0) {
    clearInterval(adPollInterval);
    document.getElementById('ad-start-btn').disabled = false;
    document.getElementById('ad-pause-btn').disabled = true;
    document.getElementById('ad-stop-btn').disabled  = true;
    document.getElementById('ad-status-label').textContent = 'Complete — all scenarios done';
    document.getElementById('ad-progress-bar').style.background = 'var(--green)';
  } else if (!state.running && state.step === 0) {
    return;
  } else {
    document.getElementById('ad-status-label').textContent = state.paused ? 'Paused' : 'Running...';
  }

  // Update commentary from latest history item
  if (state.history.length > 0) {
    const latest = state.history[state.history.length - 1];
    document.getElementById('ad-commentary').textContent = latest.commentary;
    adUpdateResult(latest);
    adUpdateTrace(latest);
  }

  // Render new timeline items
  const newItems = state.history.slice(adLastStep);
  newItems.forEach(item => adAddTimelineItem(item));
  adLastStep = state.history.length;

  // Stats
  const ok  = state.history.filter(h => h.ok && h.type !== 'init' && h.type !== 'server_ctrl').length;
  const err = state.history.filter(h => !h.ok).length;
  const rpc = state.history.filter(h => h.type && !['init','server_ctrl'].includes(h.type)).length;
  document.getElementById('ad-stat-ok').textContent  = ok;
  document.getElementById('ad-stat-err').textContent = err;
  document.getElementById('ad-stat-rpc').textContent = rpc;
}

function adUpdateResult(item) {
  const box = document.getElementById('ad-result-box');
  const cont = document.getElementById('ad-result-content');
  if (item.ok) {
    box.style.borderColor = 'rgba(62,207,142,.35)';
    box.style.background  = 'rgba(62,207,142,.05)';
    cont.innerHTML = `<div style="font-size:10px;font-weight:600;text-transform:uppercase;
      letter-spacing:.06em;color:var(--green);margin-bottom:6px">
      ${item.type || 'OK'}</div>
      <div style="font-size:13px;color:var(--text);font-family:${item.type==='DeviceData'?'monospace':'inherit'};
      word-break:break-all">${item.result}</div>`;
  } else if (item.type === 'server_ctrl') {
    box.style.borderColor = 'rgba(247,185,85,.35)';
    box.style.background  = 'rgba(247,185,85,.05)';
    cont.innerHTML = `<div style="font-size:10px;font-weight:600;text-transform:uppercase;
      letter-spacing:.06em;color:var(--amber);margin-bottom:6px">
      Server event</div>
      <div style="font-size:13px;color:var(--text)">${item.result}</div>`;
  } else {
    box.style.borderColor = 'rgba(247,111,111,.35)';
    box.style.background  = 'rgba(247,111,111,.05)';
    cont.innerHTML = `<div style="font-size:10px;font-weight:600;text-transform:uppercase;
      letter-spacing:.06em;color:var(--red);margin-bottom:6px">
      ${item.exception || 'Error'}</div>
      <div style="font-family:monospace;font-size:12px;padding:6px 10px;background:rgba(247,111,111,.08);
      border-radius:6px;margin-bottom:6px;color:var(--red)">${item.exception || 'Error'}</div>
      <div style="font-size:13px;color:var(--muted)">${item.result}</div>`;
  }
}

function adUpdateTrace(item) {
  const method = document.getElementById('ad-trace-method');
  const call   = document.getElementById('ad-trace-call');
  const anim   = document.getElementById('ad-trace-anim');
  if (item.type === 'init') {
    method.textContent = 'init';
    call.textContent   = 'Ice.Communicator initialised';
    return;
  }
  if (item.is_server_ctrl) {
    method.textContent = 'server ctrl';
    call.textContent   = item.result;
    return;
  }
  // Extract method from title
  const m = item.title.match(/(\w+)\(/);
  method.textContent = m ? m[1]+'()' : '—';
  call.textContent   = item.title;
  // Animate the line
  anim.style.width = '0%';
  anim.style.background = item.ok ? 'var(--blue)' : 'var(--red)';
  setTimeout(() => { anim.style.width = '100%'; }, 50);
  setTimeout(() => { anim.style.width = '0%'; }, 1200);
}

function adAddTimelineItem(item) {
  const tl = document.getElementById('ad-timeline');
  const div = document.createElement('div');
  div.style.cssText = 'display:flex;gap:10px;padding:8px 16px;border-bottom:0.5px solid var(--border);animation:fadeIn .3s ease';
  const numColor = item.type === 'init' ? 'var(--muted)' :
                   item.is_server_ctrl  ? 'var(--amber)'  :
                   item.ok              ? 'var(--green)'  : 'var(--red)';
  const icon = item.type === 'init' ? '·' : item.is_server_ctrl ? '⚡' : item.ok ? '✓' : '✗';
  div.innerHTML = `
    <div style="width:20px;height:20px;border-radius:50%;background:${numColor};
      display:flex;align-items:center;justify-content:center;font-size:10px;
      color:#fff;flex-shrink:0;margin-top:1px;font-weight:600">${icon}</div>
    <div style="flex:1;min-width:0">
      <div style="font-size:12px;font-weight:500;color:var(--text);
        white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${item.title}</div>
      <div style="font-size:11px;color:${item.ok ? 'var(--muted)' : 'var(--red)'};
        font-family:monospace;margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">
        ${item.exception ? item.exception + ': ' + item.result : item.result}</div>
    </div>`;
  tl.appendChild(div);
  tl.scrollTop = tl.scrollHeight;
}

</script>
</body></html>"""




# ═══════════════════════════════════════════════════════════════════
# AUTO-DEMO ENGINE
# ═══════════════════════════════════════════════════════════════════

DEMO_STATE = {
    "running": False,
    "paused":  False,
    "step":    0,
    "total":   0,
    "history": [],
}

DEMO_SCRIPT = [
    {"title": "Ice communicator initialised",
     "commentary": "Ice.initialize() reads config.client. Object Adapter starts on TCP/UDP port 10000. 8 device proxies registered with lazy initialisation.",
     "action": None},
    {"title": "getDeviceData() — basicCoffeeMaker",
     "commentary": "IIoTDevice.getDeviceData() via ICoffeeMakerPrx. Ice marshals the call over TCP. Servant returns a DeviceData dictionary with all device fields.",
     "action": {"path":"coffeeMakers/basicCoffeeMaker","action":"getDeviceData","params":{}}},
    {"title": "makeCoffee(ESPRESSO) — basicCoffeeMaker",
     "commentary": "ICoffeeMakerPrx.makeCoffee(CoffeeType.ESPRESSO). Ice marshals the enum, invokes servant, returns a typed Coffee struct: coffeeType, temperature, volume.",
     "action": {"path":"coffeeMakers/basicCoffeeMaker","action":"makeCoffee","params":{"coffeeType":"ESPRESSO"}}},
    {"title": "makeCoffee(AMERICANO) — basicCoffeeMaker",
     "commentary": "Same interface, different CoffeeType enum value. Servant brews AMERICANO at current temperature and volume settings.",
     "action": {"path":"coffeeMakers/basicCoffeeMaker","action":"makeCoffee","params":{"coffeeType":"AMERICANO"}}},
    {"title": "makeCoffee(COLDCOFFEE) → UnsupportedCoffeeTypeException",
     "commentary": "basicCoffeeMaker only supports hot drinks. COLDCOFFEE is not in allowedTypes. Servant throws UnsupportedCoffeeTypeException — Ice propagates it as a typed Python exception at the client.",
     "action": {"path":"coffeeMakers/basicCoffeeMaker","action":"makeCoffee","params":{"coffeeType":"COLDCOFFEE"}}},
    {"title": "makeCoffee(COLDCOFFEE) — coldCoffeeMaker success",
     "commentary": "coldCoffeeMaker has COLDCOFFEE in allowedTypes. Same ICoffeeMaker interface — different capability. Demonstrates device tiering via the allowedTypes sequence.",
     "action": {"path":"coffeeMakers/coldCoffeeMaker","action":"makeCoffee","params":{"coffeeType":"COLDCOFFEE"}}},
    {"title": "makeCoffee(HOTMILK) — superCoffeeMaker",
     "commentary": "superCoffeeMaker supports all 9 CoffeeType values. ISuperCoffeeMaker extends ICoffeeMaker extends IIoTDevice — Slice interface inheritance in action.",
     "action": {"path":"coffeeMakers/superCoffeeMaker","action":"makeCoffee","params":{"coffeeType":"HOTMILK"}}},
    {"title": "makeCustomCoffeeOrder() — 3 drinks in one call",
     "commentary": "ISuperCoffeeMaker.makeCustomCoffeeOrder() sends a CoffeeOrder sequence (3 SingleCoffeeOrder structs) in a single RPC call. Server brews all 3, returns Coffees[] sequence.",
     "action": {"path":"coffeeMakers/superCoffeeMaker","action":"makeCustomCoffeeOrder",
                "params":{"orders":[
                    {"coffeeType":"LATTE",      "temperature":"70","volume":"250"},
                    {"coffeeType":"ESPRESSO",   "temperature":"90","volume":"30"},
                    {"coffeeType":"COLDCOFFEE", "temperature":"5", "volume":"200"},
                ]}}},
    {"title": "changeSettings(temperature=95) — valid",
     "commentary": "IIoTDevice.changeSettings() is idempotent. temperature=95 is within [0,100] — servant updates the setting and returns void.",
     "action": {"path":"coffeeMakers/basicCoffeeMaker","action":"changeSettings","params":{"temperature":"95"}}},
    {"title": "changeSettings(temperature=999) → ValueOutOfRangeException",
     "commentary": "999 is outside [0,100]. Servant raises ValueOutOfRangeException with a reason string. Ice propagates it as a typed exception — client receives it with .reason field intact.",
     "action": {"path":"coffeeMakers/basicCoffeeMaker","action":"changeSettings","params":{"temperature":"999"}}},
    {"title": "changeSettings(badKey=x) → UnknownSettingException",
     "commentary": "'badKey' is not a recognised setting name. UnknownSettingException is raised — shows the second exception type in the IIoTDevice.changeSettings contract.",
     "action": {"path":"coffeeMakers/basicCoffeeMaker","action":"changeSettings","params":{"badKey":"x"}}},
    {"title": "microwave(HEATUP) — basicMicrowave1",
     "commentary": "IMicrowavePrx.microwave(MicrowaveMode.HEATUP). basicMicrowave1 allows HEATUP only. Returns a string result confirming mode and power level.",
     "action": {"path":"microwaves/basicMicrowave1","action":"microwave","params":{"mode":"HEATUP"}}},
    {"title": "microwave(GRILL) — basicMicrowave1 → exception",
     "commentary": "basicMicrowave1 has allowedModes=[HEATUP]. Requesting GRILL raises UnsupportedMicrowaveModeException — same restriction pattern as coffee type tiering.",
     "action": {"path":"microwaves/basicMicrowave1","action":"microwave","params":{"mode":"GRILL"}}},
    {"title": "microwave(GRILL) — superMicrowave success",
     "commentary": "superMicrowave allows all 4 modes. GRILL succeeds. Same IMicrowave interface, different allowedModes — shows how Slice interface + server config drives capability.",
     "action": {"path":"microwaves/superMicrowave","action":"microwave","params":{"mode":"GRILL"}}},
    {"title": "microwave(DEFROST) — superMicrowave",
     "commentary": "DEFROST mode on superMicrowave. Demonstrates all four MicrowaveMode enum values are exercised across the demo.",
     "action": {"path":"microwaves/superMicrowave","action":"microwave","params":{"mode":"DEFROST"}}},
    {"title": "toggleUsingSound() — basicMicrowave2",
     "commentary": "Void RPC call — no parameters, no return value. Server flips the boolean useSound field. Demonstrates stateful server-side mutation via a simple void operation.",
     "action": {"path":"microwaves/basicMicrowave2","action":"toggleUsingSound","params":{}}},
    {"title": "toggleUsingSound() again — state flip confirmed",
     "commentary": "Second call restores original state. The servant retains state between calls — proxy is stateless, servant is stateful. This is fundamental to the Ice object model.",
     "action": {"path":"microwaves/basicMicrowave2","action":"toggleUsingSound","params":{}}},
    {"title": "bulbulbul() — bulbulator1",
     "commentary": "IBulbulatorPrx.bulbulbul() — no parameters, returns a string. Servant repeats 'bul' bulRepeatNumber times. The simplest possible custom Ice interface.",
     "action": {"path":"bulbulators/bulbulator1","action":"bulbulbul","params":{}}},
    {"title": "changeSettings(bulRepeatNumber=3)",
     "commentary": "Live setting mutation on the bulbulator. Next bulbulbul() call will return only 3 repetitions instead of 5.",
     "action": {"path":"bulbulators/bulbulator1","action":"changeSettings","params":{"bulRepeatNumber":"3"}}},
    {"title": "bulbulbul() — confirms new repeat count",
     "commentary": "Returns 'bul bul bul' (3x). Confirms changeSettings() mutated servant state correctly. getDeviceData() would now show bulRepeatNumber=3.",
     "action": {"path":"bulbulators/bulbulator1","action":"bulbulbul","params":{}}},
    {"title": "getDeviceData() — superMicrowave",
     "commentary": "getDeviceData() on superMicrowave — returns all current fields including power, useSound state, and allowedModes. IIoTDevice base interface is universal across all device types.",
     "action": {"path":"microwaves/superMicrowave","action":"getDeviceData","params":{}}},
    {"title": "Network failure — Object Adapter stopped",
     "commentary": "Ice Object Adapter is stopped, simulating a server crash or network outage. Any subsequent RPC call will immediately raise ConnectionRefusedException.",
     "action": {"path":"__server__","action":"stop","params":{}}},
    {"title": "makeCoffee() during outage → ConnectionRefusedException",
     "commentary": "Client attempts proxy.makeCoffee() while server is down. ConnectionRefusedException propagates. Client enters reconnect() adaptive backoff loop (1.0s → 0.5s → 0.25s → 0.125s, max 28 retries).",
     "action": {"path":"coffeeMakers/basicCoffeeMaker","action":"makeCoffee","params":{"coffeeType":"ESPRESSO"}}},
    {"title": "Server restarted — connection restored",
     "commentary": "Object Adapter restarted. Next ice_ping() in the reconnect loop succeeds. Client prints 'Problem solved, continuing previous work.' and resumes normal operation.",
     "action": {"path":"__server__","action":"start","params":{}}},
    {"title": "makeCoffee(CAPPUCCINO) — operation resumes after reconnect",
     "commentary": "Full reconnect cycle complete. Original pending operation retried and succeeds. This is the exact utils.py reconnect() flow: test_connection → backoff loop → resume.",
     "action": {"path":"coffeeMakers/basicCoffeeMaker","action":"makeCoffee","params":{"coffeeType":"CAPPUCCINO"}}},
]

DEMO_STATE["total"] = len(DEMO_SCRIPT)
_demo_thread = None
_demo_stop   = threading.Event()
_demo_pause  = threading.Event()
_demo_pause.set()


def _run_demo():
    global ADAPTER_RUNNING
    DEMO_STATE["running"] = True
    DEMO_STATE["paused"]  = False
    DEMO_STATE["step"]    = 0
    DEMO_STATE["history"] = []

    for i, scene in enumerate(DEMO_SCRIPT):
        if _demo_stop.is_set():
            break
        _demo_pause.wait()
        DEMO_STATE["step"] = i + 1
        act = scene.get("action")
        result_data = {
            "step": i+1, "title": scene["title"],
            "commentary": scene["commentary"],
            "ok": True, "result": "", "exception": None,
            "type": "", "is_server_ctrl": False
        }

        if act is None:
            result_data["result"] = "Initialisation — no RPC call"
            result_data["type"]   = "init"

        elif act["path"] == "__server__":
            result_data["is_server_ctrl"] = True
            if act["action"] == "stop":
                ADAPTER_RUNNING = False
                add_log("warn","Ice","Object Adapter STOPPED")
                result_data["result"] = "Server stopped — ConnectionRefusedException active"
                result_data["type"]   = "server_ctrl"
            else:
                ADAPTER_RUNNING = True
                add_log("info","Ice","Object Adapter RESTARTED — localhost:10000")
                result_data["result"] = "Server restarted — connection restored"
                result_data["type"]   = "server_ctrl"

        else:
            path   = act["path"]
            action = act["action"]
            params = act["params"]

            if not ADAPTER_RUNNING:
                add_log("error","Ice","ConnectionRefusedException: connection to localhost:10000 refused")
                add_log("error","Client","Entering reconnect() backoff loop — retry 1/28")
                result_data["ok"]        = False
                result_data["exception"] = "ConnectionRefusedException"
                result_data["result"]    = "Connection refused — server not running"
                result_data["type"]      = "error"
            else:
                servant = SERVANTS.get(path)
                try:
                    rpc_call(path, action, str(params))
                    if action == "getDeviceData":
                        r = servant.getDeviceData()
                        result_data["result"] = str(r)
                        result_data["type"]   = "DeviceData"
                    elif action == "changeSettings":
                        servant.changeSettings(params)
                        result_data["result"] = "void — settings updated"
                        result_data["type"]   = "void"
                    elif action == "makeCoffee":
                        r = servant.makeCoffee(params["coffeeType"])
                        result_data["result"] = (f"Coffee ready: {r['coffeeType'].lower()}, "
                                                  f"{r['temperature']}°C, {r['volume']}ml")
                        result_data["type"]   = "Coffee"
                    elif action == "makeCustomCoffeeOrder":
                        rs = servant.makeCustomCoffeeOrder(params["orders"])
                        result_data["result"] = " | ".join(
                            f"{r['coffeeType'].lower()} {r['temperature']}°C {r['volume']}ml"
                            for r in rs)
                        result_data["type"]   = f"Coffees[{len(rs)}]"
                    elif action == "microwave":
                        r = servant.microwave(params["mode"])
                        result_data["result"] = r
                        result_data["type"]   = "string"
                    elif action == "toggleUsingSound":
                        r = servant.toggleUsingSound()
                        result_data["result"] = f"void — sound now {'ON' if r else 'OFF'}"
                        result_data["type"]   = "void"
                    elif action == "bulbulbul":
                        r = servant.bulbulbul()
                        result_data["result"] = f'"{r}"'
                        result_data["type"]   = "string"
                    add_log("ret","Client",f"{result_data['type']}: {result_data['result']}")
                except (ValueOutOfRangeException, UnknownSettingException,
                        UnsupportedCoffeeTypeException,
                        UnsupportedMicrowaveModeException) as e:
                    result_data["ok"]        = False
                    result_data["exception"] = e.__class__.__name__
                    result_data["result"]    = e.reason
                    result_data["type"]      = "exception"
                    add_log("error","Ice",  f"UserException propagated: {e}")
                    add_log("error","Client",f"Caught {e.__class__.__name__}: {e.reason}")

        DEMO_STATE["history"].append(result_data)
        time.sleep(2.6)

    DEMO_STATE["running"] = False
    DEMO_STATE["step"]    = len(DEMO_SCRIPT)
    add_log("info","Demo","Auto-demo complete — all 25 scenarios executed")


@app.route("/api/autodemo/start", methods=["POST"])
def autodemo_start():
    global _demo_thread, ADAPTER_RUNNING
    _demo_stop.clear()
    _demo_pause.set()
    ADAPTER_RUNNING = True
    if _demo_thread and _demo_thread.is_alive():
        _demo_stop.set()
        _demo_thread.join(timeout=2)
    _demo_stop.clear()
    _demo_thread = threading.Thread(target=_run_demo, daemon=True)
    _demo_thread.start()
    return jsonify({"ok": True})


@app.route("/api/autodemo/pause", methods=["POST"])
def autodemo_pause():
    action = request.json.get("action", "pause")
    if action == "pause":
        _demo_pause.clear()
        DEMO_STATE["paused"] = True
    else:
        _demo_pause.set()
        DEMO_STATE["paused"] = False
    return jsonify({"paused": DEMO_STATE["paused"]})


@app.route("/api/autodemo/stop", methods=["POST"])
def autodemo_stop():
    global ADAPTER_RUNNING
    _demo_stop.set()
    _demo_pause.set()
    DEMO_STATE["running"] = False
    DEMO_STATE["paused"]  = False
    ADAPTER_RUNNING = True
    return jsonify({"ok": True})


@app.route("/api/autodemo/state")
def autodemo_state():
    return jsonify({
        "running": DEMO_STATE["running"],
        "paused":  DEMO_STATE["paused"],
        "step":    DEMO_STATE["step"],
        "total":   DEMO_STATE["total"],
        "history": DEMO_STATE["history"],
        "script":  [{"title": s["title"], "commentary": s["commentary"]}
                    for s in DEMO_SCRIPT],
    })

@app.route("/")
def index():
    return render_template_string(HTML)


# ═══════════════════════════════════════════════════════════════════
# STARTUP
# ═══════════════════════════════════════════════════════════════════

add_log("info", "Ice", "Ice.Communicator initialised from config.client")
add_log("info", "Ice", "Object Adapter listening: tcp -h localhost -p 10000 / udp -h localhost -p 10000")
add_log("info", "Ice", "Ice.Warn.Connections=0 | Ice.RetryIntervals=-1 | InvocationTimeout=1000ms")
add_log("info", "Client", "8 device proxies registered (lazy initialisation)")
add_log("info", "Client", "Client ready — entering REPL loop")

if __name__ == "__main__":
    print("\n" + "="*55)
    print("  Project 4.2 — Smart Home ZeroC Ice Dashboard")
    print("  Open in browser: http://localhost:5050")
    print("="*55 + "\n")
    app.run(debug=False, port=5050, threaded=True)
