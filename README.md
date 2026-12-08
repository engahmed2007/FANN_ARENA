# FannArena POS – Shop Management System

A desktop-based Point of Sale (POS) and shop management system designed to simplify daily business operations, manage products, track inventory, process sales, and handle receipt printing.

## About The Project

**FannArena POS** is a Python-based desktop application built to help small businesses manage their shop operations through a simple and organized interface.

The project focuses on making product management, sales operations, inventory tracking, and printing easier and more efficient.

## Features

- **Product Management:** Manage shop products and their information.
- **Sales Management:** Handle daily sales transactions.
- **Inventory Management:** Track available product quantities and stock.
- **Database Integration:** Store and manage application data.
- **Receipt Printing:** Support receipt printing through a dedicated printer module.
- **User Interface:** Organized interface using HTML, CSS, and JavaScript templates and static assets.
- **Desktop Executable:** Build a standalone Windows application using PyInstaller.

## Technologies Used

| Technology  | Purpose                             |
| ----------- | ----------------------------------- |
| Python      | Main application logic              |
| HTML        | Application interface               |
| CSS         | Interface styling                   |
| JavaScript  | Frontend interactions               |
| Database    | Data storage and management         |
| ESC/POS     | Receipt printing                    |
| PyInstaller | Convert Python application into EXE |

## Project Structure

```text
FannArena/
│
├── app.py              # Main application
├── database.py         # Database operations
├── printer.py          # Printing functionality
├── requirements.txt    # Project dependencies
│
├── templates/          # HTML templates
│
├── static/             # CSS, JavaScript, images
│
├── image.ICO           # Application icon
│
└── README.md           # Project documentation
```

## Installation & Setup

### 1. Clone the Repository

```bash
git clone https://github.com/engahmed2007/FANN_ARENA.git
```

### 2. Navigate to the Project Directory

```bash
cd FannArena
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate the Environment

Windows:

```powershell
venv\Scripts\activate
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Run the Application

```bash
python app.py
```

## Build Windows Executable

The application can be packaged into a Windows executable using PyInstaller.

```powershell
python -m PyInstaller --clean --noconfirm --name FannArena --onedir --windowed --icon="image.ICO" --add-data "templates;templates" --add-data "static;static" --hidden-import win32timezone --collect-all escpos app.py
```

After building, the executable will be available at:

```text
dist/FannArena/FannArena.exe
```

## Requirements

- Windows operating system.
- Python 3.10 or later (development environment).
- Required Python packages listed in `requirements.txt`.
- Compatible receipt printer if printing functionality is required.

## Project Goals

- Simplify shop management.
- Improve inventory tracking.
- Organize sales operations.
- Reduce manual work.
- Provide a practical desktop solution for small businesses.

## Future Improvements

- Advanced sales analytics and reports.
- Improved inventory management.
- Enhanced user experience.
- Additional printer compatibility.
- More business management features.

## Author

**Ahmed Hatem**

Data Science & AI Student | Python Developer
https://github.com/engahmed2007
---

*FannArena POS – Making Shop Management Easier.*
