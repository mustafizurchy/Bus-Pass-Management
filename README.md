# 🚌 Bus System — Bus Pass & Ticket Management System

A desktop application built with Python for managing bus routes, fares, passes, and tickets. Features role-based access control (Admin & Commuter), PDF receipt generation with QR codes, and a modern GUI.

## ✨ Features

- **Role-Based Access** — Separate dashboards for Admin and Commuter
- **Route Management** — Add, edit, delete bus routes with stop details
- **Fare Management** — Configurable fare rules (Daily, Weekly, Monthly, Quarterly, Annual)
- **Pass Management** — Issue, renew, and revoke bus passes
- **Ticket Management** — Issue tickets for registered commuters or walk-in passengers
- **PDF Receipts** — Professional PDF generation with QR codes for passes and tickets
- **Auto-Expiry** — Passes are automatically marked as expired after their validity period
- **Payment Tracking** — Complete payment history with transaction references
- **Dashboard Analytics** — Real-time stats for routes, commuters, passes, tickets, and revenue

## 🛠️ Tech Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.x |
| GUI | Tkinter + ttkbootstrap |
| Database | SQLite 3 |
| PDF Generation | ReportLab |
| QR Codes | qrcode + Pillow |
| Packaging | PyInstaller |

## 📦 Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/mustafizurchy/Bus-Pass-Management.git
   cd Bus-Pass-Management
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application**
   ```bash
   python main.py
   ```

## 🔐 Default Login Credentials

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@bussystem.in | Admin@123 |

> Commuters can register themselves from the login screen.

## 📁 Project Structure

```
Bus Pass Management/
├── main.py                 # Entry point — login, admin & commuter dashboards
├── db_connection.py        # SQLite database connection and query helpers
├── auth_controller.py      # Authentication logic (login, register, hashing)
├── route_controller.py     # Route CRUD operations and validation
├── route_management.py     # Admin GUI — route management
├── fare_management.py      # Admin GUI — fare rule management
├── pass_management.py      # Admin GUI — pass issue, renew, revoke
├── ticket_management.py    # Admin GUI — ticket issue and cancellation
├── pdf_generator.py        # PDF receipt generation with QR codes
├── schema.sql              # Database schema and seed data
├── requirements.txt        # Python dependencies
├── BusSystem.spec          # PyInstaller build configuration
└── docs/                   # Project report, PPT, and user manual
```

## 📊 Database Schema

The application uses 5 main tables:

- **users** — Stores admin and commuter accounts
- **routes** — Bus route details with stops and schedules
- **fare_rules** — Pricing rules for different pass types
- **passes** — Issued bus passes linked to users and routes
- **tickets** — Individual bus tickets with journey details
- **payments** — Payment transaction records

## 🖥️ Screenshots

### Login Screen
The application opens with a login/register screen with tabbed navigation.

### Admin Dashboard
Admins see a dashboard with stats cards, recent activity, and sidebar navigation for managing routes, fares, passes, tickets, and commuters.

### Commuter Dashboard
Commuters can view routes, apply for passes, buy tickets, and view their history.

## 📄 Building the EXE

To build a standalone executable:

```bash
pip install pyinstaller
pyinstaller BusSystem.spec
```

The EXE will be generated in the `dist/` folder.

## 🤝 Contributing

Contributions are welcome! Whether it's a bug fix, new feature, or documentation improvement — feel free to jump in.

1. **Fork** the repo
2. **Create** a feature branch (`git checkout -b feature/awesome-feature`)
3. **Commit** your changes (`git commit -m "Add: awesome feature"`)
4. **Push** to your branch (`git push origin feature/awesome-feature`)
5. **Open** a Pull Request

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed guidelines and feature ideas.

## ⭐ Show Your Support

If you found this project helpful, give it a ⭐ on GitHub!

## 👨‍💻 Author

**Mustafizur Rahman Choudhury**

> Built as a college project demonstrating Python, SQL, OOP, and GUI programming.

## 📝 License

This project is licensed under the [MIT License](LICENSE).
