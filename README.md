# ⚡ Digital System Design (DSD) — Course & Laboratory Repository

<div align="center">

![Verilog](https://img.shields.io/badge/Language-Verilog%20HDL-blue?style=for-the-badge&logo=hardware&logoColor=white)
![Simulation](https://img.shields.io/badge/Simulator-Icarus%20Verilog%20%7C%20GTKWave-brightgreen?style=for-the-badge)
![Course](https://img.shields.io/badge/Course-Digital%20System%20Design-orange?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Complete-success?style=for-the-badge)

*A comprehensive academic archive of Register-Transfer Level (RTL) designs, Verilog implementations, coding contest solutions, and course materials for Digital System Design (DSD).*

</div>

---

## 📖 Table of Contents
1. [Overview](#-overview)
2. [Repository Structure](#-repository-structure)
3. [Key Highlights & Contents](#-key-highlights--contents)
   - [Homework Assignments (HWs)](#1-homework-assignments-hws)
   - [DSD Coding Contest](#2-dsd-coding-contest)
   - [Exams & Solutions](#3-exams--solutions)
   - [Course Slides & Docs](#4-course-slides--docs)
4. [Toolchain & Prerequisites](#-toolchain--prerequisites)
5. [Simulation & Verification Guide](#-simulation--verification-guide)
6. [Persian Summary for Students (راهنمای فارسی)](#-persian-summary-for-students-راهنمای-فارسی)
7. [License](#-license)

---

## 🔭 Overview
This repository serves as a complete academic portfolio and study resource for the **Digital System Design (DSD)** course. It contains hardware descriptions written in **Verilog HDL**, simulation testbenches, competitive RTL coding solutions, examination models, and official lecture slides.

The primary objective of these implementations is to bridge digital logic theory with practical RTL design, behavioral modeling, and waveform verification using standard open-source tools (**Icarus Verilog** and **GTKWave**).

---

## 📂 Repository Structure

The repository is neatly organized into four primary directories reflecting the course curriculum:

```text
📦 Digital_System_Design
 ┣ 📂 HWs/             # Homework assignments (Series 1 to 5)
 ┃ ┣ 📂 1/
 ┃ ┣ 📂 2/
 ┃ ┣ 📂 3/
 ┃ ┣ 📂 4/
 ┃ ┗ 📂 5/
 ┣ 📂 contest/         # DSD coding contest challenges (q1 to q6)
 ┃ ┣ 📂 q1/
 ┃ ┣ 📂 q2/
 ┃ ┣ 📂 q3/
 ┃ ┣ 📂 q4/
 ┃ ┣ 📂 q5/
 ┃ ┗ 📂 q6/
 ┣ 📂 exams/           # Midterm and Final exam preparations & RTL solutions
 ┃ ┣ 📂 midterm/
 ┃ ┗ 📂 final/
 ┗ 📂 slides/          # Course lecture slides and supplementary documentation
   ┣ 📂 docs/
   ┣ 📜 01.pdf
   ┣ 📜 02.pdf
   ┣ 📜 03.pdf
   ┗ 📜 04.pdf
```

---

## 🛠️ Key Highlights & Contents

### 1. Homework Assignments (`HWs/`)
Contains step-by-step implementations of fundamental and advanced digital systems assigned throughout the academic semester:
* **Combinational Logic:** Adders, ALUs, Multiplexers, and Decoders.
* **Sequential Logic:** Flip-flops, registers, synchronous/asynchronous counters, and complex Finite State Machines (FSMs).
* **Datapath & Control:** RTL modeling and structural wiring of multi-module digital circuits.

### 2. DSD Coding Contest (`contest/`)
Solutions to competitive hardware coding challenges (`q1` through `q6`). These problems focus on:
* Writing highly optimized, synthesized Verilog code under strict timing and area constraints.
* Edge-case handling and designing robust self-checking testbenches.

### 3. Exams & Solutions (`exams/`)
Comprehensive reviews, sample questions, and RTL solutions for course evaluations:
* **Midterm:** Covers Boolean algebra, gate-level modeling, and basic sequential circuits.
* **Final:** Focuses on complete system architecture, advanced state machines, timing analysis, and data/control path integration.

### 4. Course Slides & Docs (`slides/`)
An archive of official course presentation slides (`01.pdf` to `04.pdf`) and supplementary reference documents (`docs/`) covering the theoretical foundations of digital design and Verilog syntax.

---

## ⚙️ Toolchain & Prerequisites

To compile, simulate, and debug the Verilog modules in this repository, you need an open-source HDL simulation stack:

### Ubuntu / Debian Linux (Recommended)
```bash
sudo apt update
sudo apt install iverilog gtkwave make
```

### macOS (via Homebrew)
```bash
brew install icarus-verilog gtkwave
```

### Windows
* Download and install **Icarus Verilog for Windows** from [bleyer.org/icarus](http://bleyer.org/icarus/).
* Ensure `iverilog`, `vvp`, and `gtkwave` are added to your system's `PATH` environment variable.

---

## 🚀 Simulation & Verification Guide

Most folders inside `HWs`, `contest`, and `exams` contain Verilog source files (`*.v`) alongside their corresponding testbenches (`*_tb.v`). To simulate any design using the Linux/Unix terminal:

### Step 1: Compile the Verilog Source and Testbench
Navigate to the specific module directory and use `iverilog` to create a simulation binary:
```bash
# Syntax: iverilog -o <output_binary> <source_file.v> <testbench_file.v>
iverilog -o sim_design module.v module_tb.v
```

### Step 2: Execute the Simulation
Run the compiled binary using the simulation runtime engine (`vvp`):
```bash
vvp sim_design
```
*Note: If the testbench includes `$dumpfile("waveform.vcd")` and `$dumpvars`, running this command will generate a `.vcd` waveform file.*

### Step 3: Analyze Waveforms in GTKWave
Launch GTKWave to inspect clock edges, signal transitions, and debug logical states:
```bash
gtkwave waveform.vcd &
```

---

## 🇮🇷 Persian Summary for Students (راهنمای فارسی)

<details>
<summary><strong>کلیک کنید: توضیحات فارسی ساختار پروژه و راهنمای اجرا برای دانشجویان</strong></summary>

<br>

### درباره این ریپازیتوری
این مخزن (Repository) یک آرشیو کامل و جامع از کدهای زبان توصیف سخت‌افزار **Verilog**، طراحی‌های سطح انتقال رجیستر (RTL)، تمرین‌های عملی، سوالات مسابقه و منابع درسی مربوط به درس و آزمایشگاه **طراحی سیستم‌های دیجیتال (DSD)** است.

### معرفی پوشه‌ها و محتوا
* **پوشه `HWs/` (تمرین‌های سری ۱ تا ۵):** پیاده‌سازی مدارهای ترکیبی (مثل جمع‌کننده‌ها و ALU)، مدارهای ترتیبی (شمارنده‌ها و رجیسترها) و طراحی ماشین‌های حالت (FSM) همراه با تست‌بنج‌های مربوطه.
* **پوشه `contest/` (سوالات کنتست DSD):** پاسخ به چالش‌های برنامه‌نویسی سخت‌افزار (`q1` تا `q6`) با تمرکز بر بهینه‌سازی کد، طراحی سریع و پوشش Edge Caseها.
* **پوشه `exams/` (آزمون‌ها):** سوالات، نمونه‌کدها و راه‌حل‌های مربوط به آزمون‌های میان‌ترم (`midterm`) و پایان‌ترم (`final`).
* **پوشه `slides/` (اسلایدها و منابع):** اسلایدهای تدریس درس (`01.pdf` تا `04.pdf`) و جزوات تکمیلی در پوشه `docs`.

### نحوه اجرا و شبیه‌سازی پروژه‌ها در ترمینال لینوکس
برای اجرای کدهای ورایلاگ و مشاهده نمودارهای زمانی (Waveforms)، ابتدا ابزارهای شبیه‌سازی را نصب کنید:
```bash
sudo apt install iverilog gtkwave
```

سپس وارد پوشه هر تمرین یا سوال شده و دستورات زیر را برای اجرای شبیه‌سازی وارد کنید:
```bash
# ۱. کامپایل کردن ماژول اصلی به همراه فایل تست‌بنج
iverilog -o my_sim module.v module_tb.v

# ۲. اجرای شبیه‌سازی و تولید خروجی
vvp my_sim

# ۳. باز کردن فایل ویوفورم (VCD) در نرم‌افزار GTKWave برای تحلیل سیگنال‌ها
gtkwave dump.vcd &
```

**نکته مهم برای نوشتن Testbench:** حتماً در بلوک `initial` در فایل‌های تست‌بنج خود از دستورات زیر استفاده کنید تا سیگنال‌ها در فایل موج ذخیره شوند:
```verilog
$dumpfile("waveform.vcd");
$dumpvars(0, testbench_module_name);
```
</details>

---

## 📄 License

This project is open-source and available under the [MIT License](LICENSE). Feel free to explore the implementations and use them as study references for Verilog HDL and RTL architecture design.

<div align="center">
  <sub>Organized and developed for Digital System Design.</sub>
</div>