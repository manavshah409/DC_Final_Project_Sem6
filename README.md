# 🏠 Smart Home Appliance Control Server
### ZeroC Ice Distributed Middleware Simulation for Smart Home IoT Systems

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.x-blue?style=for-the-badge&logo=python" />
  <img src="https://img.shields.io/badge/Flask-2.x-black?style=for-the-badge&logo=flask" />
  <img src="https://img.shields.io/badge/Architecture-Distributed%20Systems-success?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Domain-IoT-orange?style=for-the-badge" />
  <img src="https://img.shields.io/badge/Middleware-ZeroC%20Ice-blueviolet?style=for-the-badge" />
</p>

<p align="center">
  A complete Smart Home Appliance Control Platform demonstrating Distributed Systems,
  Remote Procedure Calls (RPC), Middleware Architecture, Object Adapters,
  Exception Propagation, and IoT Device Management through a modern web dashboard.
</p>

---

# 📖 Overview

This project simulates a real-world **ZeroC Ice distributed middleware environment** where multiple smart home appliances are exposed as distributed servant objects and controlled remotely through strongly typed interfaces.

The platform demonstrates:

- Distributed Object Architecture
- Client–Server Communication
- RPC Invocation Lifecycle
- Middleware Abstraction Layer
- Interface Inheritance
- Exception Propagation
- Device State Synchronization
- Connection Failure Recovery
- Real-Time Monitoring Dashboard

Instead of requiring a full ZeroC Ice installation, the project faithfully reproduces Ice concepts in Python, making it portable, educational, and easy to deploy.

---

# 🎯 Project Objectives

- Design an Ice-style interface hierarchy for heterogeneous IoT devices
- Implement distributed servant objects
- Simulate Object Adapter registration and dispatching
- Create a Flask-based middleware bridge
- Build a modern interactive dashboard
- Visualize RPC communication flow
- Demonstrate middleware exception handling
- Simulate network failures and recovery
- Showcase complete distributed system lifecycle

---

# 🏗️ System Architecture

```text
┌─────────────────────────────────────┐
│         Web Dashboard UI            │
│      HTML • CSS • JavaScript        │
└─────────────────┬───────────────────┘
                  │ REST API
                  ▼
┌─────────────────────────────────────┐
│           Flask API Layer           │
│     Request Translation Layer       │
└─────────────────┬───────────────────┘
                  │ RPC Dispatch
                  ▼
┌─────────────────────────────────────┐
│          Object Adapter             │
│      Servant Registration Hub       │
└─────────────────┬───────────────────┘
                  │
 ┌────────────────┼────────────────┐
 ▼                ▼                ▼
Coffee Makers   Microwaves     Bulbulators
 Servants        Servants        Servants
```

---

# 🔄 Interface Hierarchy

```text
IIoTDevice
│
├── ICoffeeMaker
│   └── ISuperCoffeeMaker
│
├── IMicrowave
│
└── IBulbulator
```

### Base Interface

```cpp
getDeviceData()
changeSettings()
```

### Coffee Maker Interface

```cpp
makeCoffee()
```

### Super Coffee Maker Interface

```cpp
makeCustomCoffeeOrder()
```

### Microwave Interface

```cpp
microwave()
toggleUsingSound()
```

### Bulbulator Interface

```cpp
bulbulbul()
```

---

# ☕ Smart Devices

## Coffee Makers

### Basic Coffee Maker

Supported:

- ESPRESSO
- AMERICANO
- CAPPUCCINO
- LATTE

### Cold Coffee Maker

Additional support:

- COLDWATER
- COLDMILK
- COLDCOFFEE

### Super Coffee Maker

Advanced support:

- HOTWATER
- HOTMILK
- Batch Coffee Orders
- Custom Coffee Sequences

---

## 🔥 Microwaves

### Basic Microwaves

Supported:

- HEATUP

### Super Microwave

Supported:

- HEATUP
- KEEPWARM
- DEFROST
- GRILL

Additional Features:

- Adjustable Power
- Sound Toggle
- Runtime Tracking

---

## 💡 Bulbulators

Features:

- Configurable Repeat Count
- Dynamic Output Generation
- Live State Updates

---

# 📦 Registered Servants

| Object Path | Interface |
|------------|------------|
| coffeeMakers/basicCoffeeMaker | ICoffeeMaker |
| coffeeMakers/coldCoffeeMaker | ICoffeeMaker |
| coffeeMakers/superCoffeeMaker | ISuperCoffeeMaker |
| microwaves/basicMicrowave1 | IMicrowave |
| microwaves/basicMicrowave2 | IMicrowave |
| microwaves/superMicrowave | IMicrowave |
| bulbulators/bulbulator1 | IBulbulator |
| bulbulators/bulbulator2 | IBulbulator |

---

# 🚨 Distributed Exception Handling

The middleware implements strongly typed Ice-style exceptions.

## ValueOutOfRangeException

Raised when values exceed device limits.

Examples:

```python
temperature = 999
power = 2000
volume = 1000
```

---

## UnknownSettingException

```python
{"invalidKey": 123}
```

---

## UnsupportedCoffeeTypeException

```python
makeCoffee("COLDCOFFEE")
```

on a device that doesn't support cold coffee.

---

## UnsupportedMicrowaveModeException

```python
microwave("GRILL")
```

on a basic microwave.

---

## ConnectionRefusedException

Raised when the Object Adapter is offline.

---

# 🌐 REST API Endpoints

## Server Status

```http
GET /api/status
```

## Device Inventory

```http
GET /api/devices
```

## Event Logs

```http
GET /api/log
```

## Start / Stop Adapter

```http
POST /api/server
```

Request:

```json
{
  "action": "stop"
}
```

---

## Device Actions

```http
POST /api/action
```

Example:

```json
{
  "path":"coffeeMakers/basicCoffeeMaker",
  "action":"makeCoffee",
  "params":{
    "coffeeType":"ESPRESSO"
  }
}
```

---

## Auto Demo

```http
POST /api/autodemo/start
POST /api/autodemo/state
```

---

# 🖥️ Dashboard Features

## 📊 Overview

- Device Statistics
- Connection Status
- Runtime Metrics
- System Health

## 🎛 Device Control

- Coffee Brewing
- Microwave Operations
- Bulbulator Execution
- Settings Modification

## 🌐 RPC Inspector

Visualize:

```text
Client
 ↓
Proxy Invocation
 ↓
Marshalling
 ↓
Network Transport
 ↓
Servant Dispatch
 ↓
Response Return
```

## 📝 Ice Event Log

Monitor:

- Client Requests
- Middleware Events
- RPC Calls
- Exceptions
- Transport Activity

## 🎬 Auto Demo

Interactive guided walkthrough of all middleware features.

---

# 🤖 Automated Demonstration

The platform includes a 25-step educational demo covering:

✅ Coffee Operations

✅ Microwave Operations

✅ Bulbulator Operations

✅ Custom Orders

✅ Setting Changes

✅ Exception Handling

✅ Adapter Shutdown

✅ Connection Failure

✅ Retry Logic

✅ Reconnection Recovery

---

# 📊 Testing Results

| Test Category | Status |
|--------------|---------|
| Coffee Operations | ✅ PASS |
| Custom Orders | ✅ PASS |
| Microwave Operations | ✅ PASS |
| Sound Toggle | ✅ PASS |
| Bulbulator Operations | ✅ PASS |
| Settings Validation | ✅ PASS |
| Exception Handling | ✅ PASS |
| Connection Recovery | ✅ PASS |

---

# ⚡ Performance

| Metric | Observation |
|---------|------------|
| Device Operations | 0.2–0.5 ms |
| Coffee Brew Simulation | 0.2 sec |
| Microwave Simulation | 0.15 sec |
| Dashboard Polling | 2 sec |
| Auto Demo Interval | 2.4 sec |

---

# 🛠 Technology Stack

| Component | Technology |
|------------|------------|
| Language | Python 3.x |
| Backend | Flask |
| Frontend | HTML5 |
| Styling | CSS3 |
| Client Logic | JavaScript |
| Concurrency | threading |
| Logging | collections.deque |
| Middleware | ZeroC Ice Simulation |
| Dashboard Port | 5050 |
| Ice Port | 10000 (Simulated) |

---

# 🚀 Installation

## Clone Repository

```bash
git clone https://github.com/yourusername/smart-home-appliance-control-server.git
cd smart-home-appliance-control-server
```

## Create Virtual Environment

```bash
python -m venv venv
```

### Windows

```bash
venv\Scripts\activate
```

### Linux / macOS

```bash
source venv/bin/activate
```

## Install Dependencies

```bash
pip install flask
```

## Run Application

```bash
python smart_home_dashboard.py
```

## Open Dashboard

```text
http://localhost:5050
```

---

# 📁 Suggested Repository Structure

```text
project/
│
├── smart_home_dashboard.py
├── dashboard.html
├── requirements.txt
├── README.md
│
├── screenshots/
│   ├── dashboard.png
│   ├── rpc-trace.png
│   └── devices.png
│
└── docs/
    └── Project_Report.pdf
```

---

# 🎓 Academic Learning Outcomes

This project demonstrates:

- Distributed Systems
- Middleware Design
- RPC Architecture
- Object-Oriented Programming
- Interface Inheritance
- Exception Propagation
- IoT Communication Models
- Client–Server Systems
- Network Failure Recovery
- Real-Time Monitoring Systems

---

Academic Year: **2025 – 2026**

---

# 📜 License

This repository is intended for educational and academic use as part of the Distributed Systems / Internet of Things curriculum.

---

⭐ If you found this project useful, consider giving the repository a star.
