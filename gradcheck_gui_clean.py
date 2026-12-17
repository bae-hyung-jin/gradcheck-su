import os
os.environ["TK_SILENCE_DEPRECATION"] = "1"

import sys
import subprocess
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox

import seowon_core as core


BG = "#F3F6FA"
PANEL = "#FFFFFF"
TEXT = "#172033"
SUBTEXT = "#667085"
BLUE = "#2563EB"
BLUE_DARK = "#1D4ED8"
GREEN = "#16A34A"
RED = "#DC2626"
GRAY = "#6B7280"
ORANGE = "#F59E0B"

FONT = "Apple SD Gothic Neo"


class GradCheckGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("GradCheck SU - 졸업학점 계산기")
        self.root.geometry("1120x720")
        self.root.minsize(1020, 640)
        self.root.configure(bg=BG)

        self.conn = None
        self.cursor = None
        self.current_view = "graduation"

        self.setup_style()
        self.build_ui()

        self.root.after(200, self.connect_db)

    def setup_style(self):
        style = ttk.Style()

        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            "Treeview",
            font=(FONT, 10),
            rowheight=30,
            background="white",
            fieldbackground="white",
            foreground="black"
        )

        style.configure(
            "Treeview.Heading",
            font=(FONT, 11, "bold"),
            background="#EAF0F8",
            foreground="black"
        )

        style.configure(
            "TCombobox",
            font=(FONT, 11),
            fieldbackground="white",
            foreground="black"
        )

    def build_ui(self):
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=24, pady=(20, 8))

        tk.Label(
            header,
            text="GradCheck SU",
            bg=BG,
            fg=TEXT,
            font=(FONT, 28, "bold")
        ).pack(anchor="w")

        tk.Label(
            header,
            text="수강내역 기반 졸업요건 자동 계산 시스템",
            bg=BG,
            fg=SUBTEXT,
            font=(FONT, 12)
        ).pack(anchor="w")

        self.status_label = tk.Label(
            self.root,
            text="DB 연결 대기 중...",
            bg=BG,
            fg=SUBTEXT,
            font=(FONT, 11)
        )
        self.status_label.pack(anchor="w", padx=24, pady=(0, 10))

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=24, pady=10)

        menu = tk.Frame(body, bg=PANEL, bd=1, relief="solid", width=270)
        menu.pack(side="left", fill="y", padx=(0, 16))
        menu.pack_propagate(False)

        tk.Label(
            menu,
            text="메뉴",
            bg=PANEL,
            fg=TEXT,
            font=(FONT, 18, "bold")
        ).pack(anchor="w", padx=18, pady=(18, 12))

        self.add_menu_button(
            menu,
            "통합정보 성적/과목 가져오기",
            self.run_grade_crawler,
            bg=ORANGE
        )

        self.add_menu_button(menu, "졸업요건 확인", self.show_graduation)
        self.add_menu_button(menu, "과목 목록 조회", self.show_subjects)
        self.add_menu_button(menu, "수강내역 조회", self.show_history)
        self.add_menu_button(menu, "졸업기준 조회", self.show_rules)
        self.add_menu_button(menu, "졸업기준 설정", self.open_rule_dialog)
        self.add_menu_button(menu, "DB 다시 연결", self.reconnect_db, bg="#14B8A6")
        self.add_menu_button(menu, "새로고침", self.refresh, bg=GRAY)

        tk.Label(
            menu,
            text=(
                "※ 성적 자동 가져오기는 별도 콘솔에서 실행됩니다.\n"
                "브라우저 로그인 후 터미널 안내에 따라 Enter를 누르세요."
            ),
            bg=PANEL,
            fg=SUBTEXT,
            justify="left",
            font=(FONT, 9)
        ).pack(anchor="w", padx=16, pady=(18, 8))

        tk.Button(
            menu,
            text="종료",
            command=self.close,
            bg="#111827",
            fg="white",
            relief="flat",
            font=(FONT, 12, "bold"),
            height=2
        ).pack(side="bottom", fill="x", padx=16, pady=18)

        content = tk.Frame(body, bg=BG)
        content.pack(side="right", fill="both", expand=True)

        controls = tk.Frame(content, bg=BG)
        controls.pack(fill="x", pady=(0, 10))

        tk.Label(
            controls,
            text="졸업유형",
            bg=BG,
            fg=TEXT,
            font=(FONT, 12, "bold")
        ).pack(side="left")

        self.track_var = tk.StringVar(value="복수전공")

        self.track_combo = ttk.Combobox(
            controls,
            textvariable=self.track_var,
            values=["단수전공", "복수전공"],
            state="readonly",
            width=14
        )
        self.track_combo.pack(side="left", padx=8)

        tk.Button(
            controls,
            text="확인",
            command=self.show_graduation,
            bg=BLUE,
            fg="white",
            relief="flat",
            font=(FONT, 10, "bold"),
            padx=16,
            pady=4
        ).pack(side="left")

        self.title_label = tk.Label(
            content,
            text="결과",
            bg=BG,
            fg=TEXT,
            font=(FONT, 18, "bold")
        )
        self.title_label.pack(anchor="w", pady=(0, 8))

        table_box = tk.Frame(content, bg="white", bd=1, relief="solid")
        table_box.pack(fill="both", expand=True)

        self.tree = ttk.Treeview(table_box, show="headings")
        self.tree.pack(side="left", fill="both", expand=True)

        scroll = ttk.Scrollbar(table_box, orient="vertical", command=self.tree.yview)
        scroll.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scroll.set)

        self.set_table(["안내"], [["GUI 화면은 정상 표시되었습니다. DB 연결 중입니다..."]])

    def add_menu_button(self, parent, text, command, bg=BLUE):
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg="white",
            activebackground=BLUE_DARK,
            activeforeground="white",
            relief="flat",
            font=(FONT, 11, "bold"),
            height=2,
            cursor="hand2"
        )
        btn.pack(fill="x", padx=16, pady=5)
        return btn

    # =========================
    # DB 연결
    # =========================
    def connect_db(self):
        try:
            self.conn = core.get_connection()
            self.cursor = self.conn.cursor()
            self.status_label.config(text="DB 연결 성공: univ_calc", fg=GREEN)
            self.show_graduation()

        except Exception as e:
            self.conn = None
            self.cursor = None
            self.status_label.config(text="DB 연결 실패", fg=RED)
            self.set_table(["오류"], [[str(e)]])
            messagebox.showerror(
                "DB 연결 실패",
                f"DB 연결 중 오류가 발생했습니다.\n\n{e}\n\nDocker SQL Server가 실행 중인지 확인하세요."
            )

    def reconnect_db(self):
        try:
            if self.cursor:
                self.cursor.close()
            if self.conn:
                self.conn.close()
        except Exception:
            pass

        self.cursor = None
        self.conn = None
        self.status_label.config(text="DB 다시 연결 중...", fg=SUBTEXT)
        self.root.after(100, self.connect_db)

    def require_db(self):
        if self.cursor is None:
            messagebox.showwarning(
                "DB 연결 필요",
                "DB가 연결되지 않았습니다.\nDocker SQL Server를 확인하고 DB 다시 연결을 눌러주세요."
            )
            return False
        return True

    # =========================
    # 테이블 표시
    # =========================
    def set_table(self, columns, rows):
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = columns

        for col in columns:
            self.tree.heading(col, text=col)

            width = 140

            if col in ["과목명", "오류", "안내"]:
                width = 380
            elif col == "상태":
                width = 180
            elif col == "과목코드":
                width = 130

            self.tree.column(col, width=width, anchor="center")

        for row in rows:
            self.tree.insert("", "end", values=row)

    # =========================
    # 조회 기능
    # =========================
    def show_graduation(self):
        if not self.require_db():
            return

        try:
            self.current_view = "graduation"
            track = self.track_var.get()

            columns, rows = core.get_graduation_result(self.cursor, track)

            self.title_label.config(text=f"졸업요건 확인 결과 ({track})")
            self.set_table(columns, rows)

        except Exception as e:
            messagebox.showerror("졸업요건 확인 오류", str(e))

    def show_subjects(self):
        if not self.require_db():
            return

        try:
            self.current_view = "subjects"

            columns, rows = core.get_subject_list(self.cursor)

            self.title_label.config(text="과목 목록 조회")
            self.set_table(columns, rows)

        except Exception as e:
            messagebox.showerror("과목 목록 조회 오류", str(e))

    def show_history(self):
        if not self.require_db():
            return

        try:
            self.current_view = "history"

            columns, rows = core.get_course_history(self.cursor)

            self.title_label.config(text="수강내역 조회")
            self.set_table(columns, rows)

        except Exception as e:
            messagebox.showerror("수강내역 조회 오류", str(e))

    def show_rules(self):
        if not self.require_db():
            return

        try:
            self.current_view = "rules"

            columns, rows = core.get_graduation_rules(self.cursor)

            self.title_label.config(text="졸업기준 조회")
            self.set_table(columns, rows)

        except Exception as e:
            messagebox.showerror("졸업기준 조회 오류", str(e))

    # =========================
    # 크롤러 실행
    # =========================
    def run_grade_crawler(self):
        """
        Tkinter 안에서 Selenium을 직접 실행하면 macOS에서 Tcl 오류가 날 수 있음.
        그래서 seowon.py --crawler 를 별도 프로세스로 실행함.
        """
        if not self.require_db():
            return

        project_dir = Path(__file__).parent
        seowon_path = project_dir / "seowon.py"

        if not seowon_path.exists():
            messagebox.showerror(
                "크롤러 파일 없음",
                "seowon.py 파일을 찾을 수 없습니다.\n"
                "gradcheck_gui_clean.py와 seowon.py가 같은 폴더에 있어야 합니다."
            )
            return

        messagebox.showinfo(
            "통합정보 성적/과목 가져오기",
            "크롤러를 별도 콘솔 프로세스로 실행합니다.\n\n"
            "터미널에 안내가 나오면 그대로 진행하세요.\n"
            "크롤러가 끝난 뒤 GUI에서 'DB 다시 연결' 또는 '과목 목록 조회'를 눌러주세요."
        )

        try:
            subprocess.Popen(
                [sys.executable, str(seowon_path), "--crawler"],
                cwd=str(project_dir)
            )

        except Exception as e:
            messagebox.showerror("크롤러 실행 오류", str(e))

    # =========================
    # 졸업기준 설정
    # =========================
    def open_rule_dialog(self):
        if not self.require_db():
            return

        win = tk.Toplevel(self.root)
        win.title("졸업기준 설정")
        win.geometry("520x500")
        win.configure(bg="#FFFFFF")
        win.resizable(False, False)
        win.transient(self.root)
        win.lift()
        win.focus_force()
        win.grab_set()

        tk.Label(
            win,
            text="졸업기준 설정",
            bg="#FFFFFF",
            fg="#111827",
            font=(FONT, 20, "bold")
        ).pack(anchor="w", padx=26, pady=(24, 4))

        tk.Label(
            win,
            text="졸업유형을 선택하고 목표학점을 입력하세요.",
            bg="#FFFFFF",
            fg="#4B5563",
            font=(FONT, 11)
        ).pack(anchor="w", padx=26, pady=(0, 18))

        form = tk.Frame(win, bg="#FFFFFF")
        form.pack(fill="both", expand=True, padx=26, pady=6)
        form.grid_columnconfigure(1, weight=1)

        tk.Label(
            form,
            text="졸업유형",
            bg="#FFFFFF",
            fg="#111827",
            font=(FONT, 11, "bold")
        ).grid(row=0, column=0, sticky="w", pady=10)

        track_var = tk.StringVar(value=self.track_var.get())

        track_combo = ttk.Combobox(
            form,
            textvariable=track_var,
            values=["단수전공", "복수전공"],
            state="readonly"
        )
        track_combo.grid(row=0, column=1, sticky="ew", padx=(18, 0), pady=10)

        entries = {}

        def add_entry(row, label, value):
            tk.Label(
                form,
                text=f"{label} 목표학점",
                bg="#FFFFFF",
                fg="#111827",
                font=(FONT, 11)
            ).grid(row=row, column=0, sticky="w", pady=10)

            entry = tk.Entry(
                form,
                bg="#FFFFFF",
                fg="#000000",
                insertbackground="#000000",
                font=(FONT, 12),
                relief="solid",
                bd=1
            )
            entry.insert(0, value)
            entry.grid(row=row, column=1, sticky="ew", padx=(18, 0), pady=10, ipady=5)
            entries[label] = entry

        add_entry(1, "전체", "130")
        add_entry(2, "전공", "36")
        add_entry(3, "교양", "40")
        add_entry(4, "복수전공", "36")

        note = tk.Label(
            form,
            text="※ 일반선택은 필수 조건이 아니므로 0점으로 저장됩니다.",
            bg="#FFFFFF",
            fg="#6B7280",
            font=(FONT, 10)
        )
        note.grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 12))

        def update_defaults(event=None):
            if track_var.get() == "단수전공":
                entries["전공"].config(state="normal")
                entries["전공"].delete(0, tk.END)
                entries["전공"].insert(0, "70")

                entries["복수전공"].config(state="normal")
                entries["복수전공"].delete(0, tk.END)
                entries["복수전공"].insert(0, "0")
                entries["복수전공"].config(
                    state="disabled",
                    disabledbackground="#E5E7EB",
                    disabledforeground="#6B7280"
                )
            else:
                entries["전공"].config(state="normal")
                entries["전공"].delete(0, tk.END)
                entries["전공"].insert(0, "36")

                entries["복수전공"].config(state="normal")
                entries["복수전공"].delete(0, tk.END)
                entries["복수전공"].insert(0, "36")

        track_combo.bind("<<ComboboxSelected>>", update_defaults)
        update_defaults()

        buttons = tk.Frame(win, bg="#FFFFFF")
        buttons.pack(fill="x", padx=26, pady=(6, 24))

        def save():
            try:
                track = track_var.get()
                total = int(entries["전체"].get().strip())
                major = int(entries["전공"].get().strip())
                liberal = int(entries["교양"].get().strip())

                double_major = None

                if track == "복수전공":
                    double_major = int(entries["복수전공"].get().strip())

                core.save_graduation_rules(
                    self.conn,
                    track,
                    total,
                    major,
                    liberal,
                    double_major
                )

                self.track_var.set(track)

                messagebox.showinfo(
                    "저장 완료",
                    f"{track} 졸업기준이 저장되었습니다."
                )

                win.destroy()
                self.show_rules()

            except ValueError:
                messagebox.showwarning("입력 오류", "학점은 숫자로 입력해야 합니다.")

            except Exception as e:
                messagebox.showerror("저장 오류", str(e))

        tk.Button(
            buttons,
            text="저장",
            command=save,
            bg=BLUE,
            fg="white",
            relief="flat",
            font=(FONT, 12, "bold"),
            height=2
        ).pack(side="left", fill="x", expand=True, padx=(0, 6))

        tk.Button(
            buttons,
            text="취소",
            command=win.destroy,
            bg=GRAY,
            fg="white",
            relief="flat",
            font=(FONT, 12, "bold"),
            height=2
        ).pack(side="left", fill="x", expand=True, padx=(6, 0))

    def refresh(self):
        if self.current_view == "subjects":
            self.show_subjects()
        elif self.current_view == "history":
            self.show_history()
        elif self.current_view == "rules":
            self.show_rules()
        else:
            self.show_graduation()

    def close(self):
        try:
            if self.cursor:
                self.cursor.close()
            if self.conn:
                self.conn.close()
        except Exception:
            pass

        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = GradCheckGUI(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()