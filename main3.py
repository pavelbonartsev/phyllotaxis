import sys
import numpy as np
from PyQt6.QtWidgets import *
from PyQt6.QtCore import Qt, QSettings, QTimer
from PyQt6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPixmap
from scipy.spatial import KDTree, ConvexHull
import pyqtgraph as pg

GOLDEN_RATIO = (1 + np.sqrt(5)) / 2
GOLDEN_ANGLE = 360 / (GOLDEN_RATIO ** 2)
LUCAS_ANGLE = 360 / (3 + 1/GOLDEN_RATIO)
SECONDARY_ANGLE = 360 / (4 + 1/GOLDEN_RATIO)
ANOMALOUS_ANGLE = 360 / (2 + 1/(2 + 1/GOLDEN_RATIO))

FIBONACCI = [1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233]
APPROXIMATIONS = ["0/1", "1/2", "1/3", "2/5", "3/8", "5/13",
                  "8/21", "13/34", "21/55", "34/89", "55/144", "89/233"]

DARK_TEXT = "#2c3e50"
LIGHT_BG = "#ecf0f1"
ACCENT_BLUE = "#3498db"
ACCENT_ORANGE = "#f39c12"
ACCENT_GREEN = "#27ae60"
ACCENT_RED = "#e74c3c"
ACCENT_PURPLE = "#9b59b6"


class Plant:
    def __init__(self, name, latin, spirals, base_color, description,
                 form='flat', base_scale=0.8, growth_power=0.5,
                 noise=0.0, contour_scale=1.0, initial_pattern='spiral',
                 rib_count=None, J=1, t_param=2, sequence_type='normal', gamma=90.0):
        self.name = name
        self.latin = latin
        self.spirals = spirals
        self.base_color = base_color
        self.description = description
        self.form = form
        self.base_scale = base_scale
        self.growth_power = growth_power
        self.noise = noise
        self.contour_scale = contour_scale
        self.initial_pattern = initial_pattern
        self.rib_count = rib_count
        self.J = J
        self.t_param = t_param
        self.sequence_type = sequence_type
        self.gamma = gamma

    def theoretical_angle(self):
        if self.sequence_type == 'normal':
            return 360 / (self.J * (self.t_param + 1/GOLDEN_RATIO))
        elif self.sequence_type == 'anomalous':
            return 360 / (self.J * (2 + 1/(self.t_param + 1/GOLDEN_RATIO)))
        else:
            return GOLDEN_ANGLE

    def generate_points(self, n, angle, scale_factor, power=None, noise_level=None, gamma=None):
        if power is None:
            power = self.growth_power
        if noise_level is None:
            noise_level = self.noise
        if gamma is None:
            gamma = self.gamma

        angle_rad = np.radians(angle)
        gamma_rad = np.radians(gamma)
        indices = np.arange(n)
        r_base = scale_factor * np.power(indices + 1, power)
        theta = indices * angle_rad

        if self.form == 'cone':
            t = indices / max(n, 1)
            r = r_base * (1 - t * 0.3)
        elif self.form == 'cylinder':
            r = np.ones(n) * scale_factor * 5
        elif self.form == 'pineapple':
            t = indices / max(n, 1)
            ellipsoid = np.sqrt(1 - (1 - 2 * t) ** 2 * 0.7)
            r = r_base * (0.6 + 0.4 * ellipsoid)
            theta = indices * angle_rad + 0.05 * np.sin(indices * 3 * angle_rad)
        elif self.form == 'cactus':
            t = indices / max(n, 1)
            r_base = scale_factor * np.log1p(indices * 0.5) * 2.0
            cone_factor = 0.9 + 0.2 * (1 - t)
            rib = self.rib_count if self.rib_count else 13
            rib_modulation = 1 + 0.03 * np.sin(indices * rib * angle_rad * 0.5)
            r = r_base * cone_factor * rib_modulation
            if self.initial_pattern == 'decussate' and n < 40:
                phase = (indices // 2) * np.radians(180)
                theta = phase + (indices % 2) * np.radians(90)
            elif self.initial_pattern == 'whorl3' and n < 60:
                theta = indices * np.radians(120) + 0.02 * np.sin(indices * 3 * angle_rad)
            else:
                theta = indices * angle_rad
        elif self.form == 'rosette':
            r = scale_factor * np.power(indices + 1, power * 0.8)
            theta = indices * angle_rad
        elif self.form == 'costus':
            r = scale_factor * np.power(indices + 1, power)
            theta = indices * angle_rad
            r += 0.1 * scale_factor * np.sin(indices * 0.5)
        elif self.form == 'fractal':
            r = scale_factor * np.power(indices + 1, power) * (1 + 0.2 * np.sin(indices * 0.1))
            theta = indices * angle_rad
        else:
            r = r_base
            theta = indices * angle_rad

        if gamma != 90.0:
            theta += gamma_rad * np.sin(indices * 0.1)

        if noise_level > 0:
            np.random.seed(42)
            r += np.random.normal(0, noise_level * scale_factor, n)
            theta += np.random.normal(0, noise_level * 0.1, n)

        x = r * np.cos(theta)
        y = r * np.sin(theta)
        return x, y, indices


PLANTS = {
    'Подсолнух (Helianthus annuus)': Plant(
        'Подсолнух', 'Helianthus annuus', [34, 55, 89],
        '#8B4513',
        'Семена по двойным спиралям. Классический объект.',
        form='flat', base_scale=0.8, growth_power=0.5, noise=0.0,
        contour_scale=1.0, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Сосна (Pinus sylvestris)': Plant(
        'Сосна', 'Pinus sylvestris', [8, 13, 21],
        '#8B5A2B',
        'Чешуйки по спиралям на конусе.',
        form='cone', base_scale=0.6, growth_power=0.5, noise=0.02,
        contour_scale=0.9, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Ель (Picea abies)': Plant(
        'Ель', 'Picea abies', [8, 13, 21],
        '#8B4513',
        'Вытянутая форма, крутые спирали.',
        form='cone', base_scale=0.55, growth_power=0.55, noise=0.02,
        contour_scale=0.9, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Ананас (Ananas comosus)': Plant(
        'Ананас', 'Ananas comosus', [5, 8, 13, 21],
        '#DAA520',
        'Тройные спирали (5, 8, 13), гексагональная упаковка.',
        form='pineapple', base_scale=0.9, growth_power=0.48,
        noise=0.008, contour_scale=1.05, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Маргаритка (Bellis perennis)': Plant(
        'Маргаритка', 'Bellis perennis', [13, 21, 34],
        '#FFFFFF',
        'Соцветие-корзинка, двойные спирали.',
        form='flat', base_scale=0.75, growth_power=0.5, noise=0.01,
        contour_scale=1.0, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Кактус (Echinocactus)': Plant(
        'Кактус', 'Echinocactus', [13, 8, 21, 5],
        '#2E8B57',
        'Шаровидная форма, 13 рёбер, спирали 13/8.',
        form='cactus', base_scale=1.0, growth_power=0.25,
        noise=0.005, contour_scale=1.15, initial_pattern='spiral', rib_count=13,
        J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Ворсянка (Dipsacus)': Plant(
        'Ворсянка', 'Dipsacus fullonum', [2, 3, 5, 8],
        '#A0522D',
        'Перекрёстное и спиральное расположение, бивеерность.',
        form='flat', base_scale=0.7, growth_power=0.5, noise=0.01,
        contour_scale=1.0, J=2, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Costus (костус)': Plant(
        'Costus', 'Costus speciosus', [1, 7, 8, 15],
        '#CD853F',
        'Особый случай — спиральная моностиха, угол ~47°.',
        form='costus', base_scale=0.8, growth_power=0.5, noise=0.02,
        contour_scale=1.0, J=1, t_param=7, sequence_type='normal', gamma=90.0
    ),
    'Очиток (Sedum)': Plant(
        'Очиток', 'Sedum reflexum', [5, 8, 13],
        '#9ACD32',
        'Суккулент, розетка.',
        form='rosette', base_scale=0.8, growth_power=0.4, noise=0.01,
        contour_scale=1.1, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Эхеверия (Echeveria)': Plant(
        'Эхеверия', 'Echeveria elegans', [5, 8, 13, 21],
        '#98FB98',
        'Идеальная розетка — каменная роза.',
        form='rosette', base_scale=0.7, growth_power=0.38, noise=0.01,
        contour_scale=1.0, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Астра (Aster)': Plant(
        'Астра', 'Aster', [21, 34, 55],
        '#9370DB',
        'Сложное соцветие, крупные числа Фибоначчи.',
        form='flat', base_scale=0.85, growth_power=0.5, noise=0.01,
        contour_scale=1.0, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Артишок (Cynara)': Plant(
        'Артишок', 'Cynara cardunculus', [34, 55, 89],
        '#6B8E23',
        'Эффект возрастания филлотаксиса.',
        form='flat', base_scale=0.9, growth_power=0.55, noise=0.0,
        contour_scale=1.0, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Капуста романеско': Plant(
        'Капуста романеско', 'Brassica oleracea convar. botrytis var. botrytis', [34, 55],
        '#7CFC00',
        'Фрактальный филлотаксис, самоподобие.',
        form='fractal', base_scale=0.8, growth_power=0.5, noise=0.0,
        contour_scale=1.0, J=1, t_param=2, sequence_type='normal', gamma=90.0
    ),
    'Люка-филлотаксис (99.5°)': Plant(
        'Люка (99.5°)', 'Пример', [3, 4, 7, 11],
        '#B8860B',
        'Последовательность Люка (1,3,4,7,11,…), угол 99.5°.',
        form='flat', base_scale=0.8, growth_power=0.5, noise=0.0,
        contour_scale=1.0, J=1, t_param=3, sequence_type='normal', gamma=90.0
    ),
    'Второй дополнительный (78°)': Plant(
        '78° (второй доп.)', 'Пример', [4, 5, 9, 14],
        '#B8860B',
        'Последовательность ⟨1,4,5,9,14,…⟩, угол 78°.',
        form='flat', base_scale=0.8, growth_power=0.5, noise=0.0,
        contour_scale=1.0, J=1, t_param=4, sequence_type='normal', gamma=90.0
    ),
    'Аномальный (151°)': Plant(
        'Аномальный (151°)', 'Пример', [2, 5, 7, 12],
        '#B8860B',
        'Первая побочная последовательность ⟨2,5,7,12,19,…⟩, угол 151°.',
        form='flat', base_scale=0.8, growth_power=0.5, noise=0.0,
        contour_scale=1.0, J=1, t_param=2, sequence_type='anomalous', gamma=90.0
    ),
}


class PhyllotaxisCanvas(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(700, 700)
        self.setStyleSheet("background-color: white; border: 2px solid #bdc3c7; border-radius: 10px;")

        self.n_points = 500
        self.angle = GOLDEN_ANGLE
        self.point_size = 4
        self.show_spirals = True
        self.spiral_left = 34
        self.spiral_right = 55
        self.show_third_spiral = False
        self.third_spiral_value = 5
        self.show_genetic_spiral = False
        self.show_contour = False
        self.color_scheme = 'default'

        self.current_plant_name = list(PLANTS.keys())[0]
        self.current_plant = PLANTS[self.current_plant_name]

        self.growth_power = self.current_plant.growth_power
        self.noise_level = self.current_plant.noise
        self.base_scale = self.current_plant.base_scale
        self.J = self.current_plant.J
        self.t_param = self.current_plant.t_param
        self.sequence_type = self.current_plant.sequence_type
        self.gamma = self.current_plant.gamma

        self.cached_x = None
        self.cached_y = None
        self.cached_indices = None
        self.last_params = None

    def set_plant(self, name):
        if name == self.current_plant_name:
            return
        self.current_plant_name = name
        self.current_plant = PLANTS[name]
        self.base_scale = self.current_plant.base_scale
        self.growth_power = self.current_plant.growth_power
        self.noise_level = self.current_plant.noise
        self.J = self.current_plant.J
        self.t_param = self.current_plant.t_param
        self.sequence_type = self.current_plant.sequence_type
        self.gamma = self.current_plant.gamma
        if len(self.current_plant.spirals) >= 2:
            self.spiral_left = self.current_plant.spirals[0]
            self.spiral_right = self.current_plant.spirals[1]
        if len(self.current_plant.spirals) >= 3:
            self.third_spiral_value = self.current_plant.spirals[2]
        self.invalidate_cache()
        self.update()

    def invalidate_cache(self):
        self.cached_x = None
        self.cached_y = None
        self.cached_indices = None
        self.last_params = None

    def get_points(self):
        params = (self.n_points, self.angle, self.base_scale,
                  self.growth_power, self.noise_level, self.J, self.t_param, self.sequence_type, self.gamma)
        if self.last_params == params and self.cached_x is not None:
            return self.cached_x, self.cached_y, self.cached_indices

        x, y, idx = self.current_plant.generate_points(
            self.n_points, self.angle, self.base_scale,
            power=self.growth_power, noise_level=self.noise_level, gamma=self.gamma
        )
        self.cached_x = x
        self.cached_y = y
        self.cached_indices = idx
        self.last_params = params
        return x, y, idx

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), Qt.GlobalColor.white)

        w, h = self.width(), self.height()
        cx, cy = w // 2, h // 2

        x, y, indices = self.get_points()
        if len(x) == 0:
            return

        max_coord = max(abs(x).max(), abs(y).max())
        if max_coord == 0:
            return
        scale_factor = min(w, h) * 0.45 / max_coord

        if self.show_contour:
            try:
                contour_scale = self.current_plant.contour_scale or 1.0
                radius = max_coord * scale_factor * contour_scale
                painter.setPen(QPen(QColor(180, 180, 180), 1, Qt.PenStyle.DashLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(cx - radius, cy - radius, radius * 2, radius * 2)
            except:
                pass

        if self.show_genetic_spiral and len(indices) > 1:
            painter.setPen(QPen(QColor(200, 0, 0), 1, Qt.PenStyle.DotLine))
            for i in range(len(indices)-1):
                xi1 = cx + x[i] * scale_factor
                yi1 = cy + y[i] * scale_factor
                xi2 = cx + x[i+1] * scale_factor
                yi2 = cy + y[i+1] * scale_factor
                painter.drawLine(int(xi1), int(yi1), int(xi2), int(yi2))

        for i, (xi, yi) in enumerate(zip(x, y)):
            px = int(cx + xi * scale_factor)
            py = int(cy + yi * scale_factor)
            if px < 0 or px >= w or py < 0 or py >= h:
                continue

            is_left = (self.show_spirals and self.spiral_left > 0 and
                       i > 10 and i % self.spiral_left == 0)
            is_right = (self.show_spirals and self.spiral_right > 0 and
                        i > 15 and i % self.spiral_right == 0)
            is_third = (self.show_third_spiral and self.third_spiral_value > 0 and
                        i > 5 and i % self.third_spiral_value == 0)

            if self.color_scheme == 'gradient':
                t = i / max(1, self.n_points - 1)
                base = QColor(self.current_plant.base_color)
                r = base.red() + int((255 - base.red()) * t * 0.3)
                g = base.green() + int((255 - base.green()) * t * 0.3)
                b = base.blue() + int((255 - base.blue()) * t * 0.3)
                color = QColor(r, g, b)
            elif self.color_scheme == 'monochrome':
                color = QColor(80, 80, 80)
            else:
                color = QColor(self.current_plant.base_color)

            if is_left:
                painter.setBrush(QBrush(QColor(0, 200, 255)))
                painter.setPen(QPen(QColor(0, 0, 150), 1.5))
                size = self.point_size + 4
            elif is_right:
                painter.setBrush(QBrush(QColor(100, 255, 100)))
                painter.setPen(QPen(QColor(0, 100, 0), 1.5))
                size = self.point_size + 4
            elif is_third:
                painter.setBrush(QBrush(QColor(255, 165, 0)))
                painter.setPen(QPen(QColor(200, 100, 0), 1.5))
                size = self.point_size + 4
            else:
                painter.setBrush(QBrush(color))
                painter.setPen(QPen(QColor(0, 0, 0), 0.5))
                size = self.point_size

            painter.drawEllipse(px - size // 2, py - size // 2, size, size)

        painter.setBrush(QBrush(QColor(0, 0, 0)))
        painter.setPen(QPen(QColor(0, 0, 0), 1))
        painter.drawEllipse(cx - 4, cy - 4, 8, 8)

        painter.setPen(QPen(QColor(80, 80, 80), 1))
        painter.setFont(QFont("Segoe UI", 9))
        painter.drawText(15, 25, f"Угол d: {self.angle:.2f}°")
        painter.drawText(15, 45, f"Элементов: {self.n_points}")
        painter.drawText(15, 65, f"Рост: n^{self.growth_power:.2f}")
        if self.noise_level > 0:
            painter.drawText(15, 85, f"Шум: {self.noise_level:.3f}")


class AuthorsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Об авторах")
        self.resize(400, 200)
        layout = QVBoxLayout(self)

        text = QLabel()
        text.setWordWrap(True)
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text.setText("""
            <h2>Проект "Филлотаксис"</h2>
            <p><b>Авторы:</b> Бонарцев Павел, Александров Денис</p>
            <p><b>Руководитель:</b> Бонвеч Елена Алексеевна</p>
            <p>ГБОУ Школа №192, Москва, 2026</p>
            <p>Программа моделирования филлотаксиса для исследования оптимальности золотого сечения.</p>
        """)
        layout.addWidget(text)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)


class GlossaryDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Словарь терминов")
        self.resize(600, 500)
        layout = QVBoxLayout(self)

        text = QTextEdit()
        text.setReadOnly(True)
        text.setHtml("""
        <h2>Основные термины филлотаксиса</h2>
        <dl>
            <dt><b>Золотое сечение τ</b></dt>
            <dd>Число τ = (1+√5)/2 ≈ 1.618034. Обладает свойством τ² = τ+1. Встречается в пропорциях многих природных объектов.</dd>
            <dt><b>Золотой угол</b></dt>
            <dd>Угол 360°/τ² ≈ 137.507764°. При таком угле расхождения элементы располагаются наиболее равномерно, без перекрытий и пустот.</dd>
            <dt><b>Угол расхождения d</b></dt>
            <dd>Угол между последовательными элементами (примордиями) на генетической спирали. Является основным параметром филлотаксиса.</dd>
            <dt><b>Числа Фибоначчи</b></dt>
            <dd>Последовательность 1,1,2,3,5,8,13,21,34,55,89,144,233,... Каждый член равен сумме двух предыдущих. Связаны с числом спиралей (парастих) у растений.</dd>
            <dt><b>Парастихи (спирали Фибоначчи)</b></dt>
            <dd>Семейства спиралей, соединяющие соседние элементы. Числа спиралей в двух направлениях обычно являются последовательными числами Фибоначчи (например, 34 и 55 у подсолнуха).</dd>
            <dt><b>Основная теорема филлотаксиса</b></dt>
            <dd>Если пара (m, n) является видимой и встречной, то угол расхождения d лежит между дробями u/m и v/n, где u, v – круговые числа, удовлетворяющие условию |mv - nu| = 1. На практике это означает, что d приближается дробями Фибоначчи.</dd>
            <dt><b>Пластохронное отношение R</b></dt>
            <dd>Отношение расстояний от центра двух последовательных элементов. Связано с законом роста: r ∝ R^t. В программе используется ln R.</dd>
            <dt><b>Аллометрический закон роста</b></dt>
            <dd>Закон, по которому расстояние элемента от центра пропорционально его порядковому номеру в степени p: r = a·n^p. Параметр p (закон роста) влияет на плотность упаковки.</dd>
            <dt><b>Индекс Ричардса P.I.</b></dt>
            <dd>Эмпирический индекс, связывающий пластохронное отношение с филлотаксисом: P.I. = 0.379 - 2.3925·log₁₀(ln R). Для ортогональных систем Фибоначчи даёт целые числа.</dd>
            <dt><b>Объёмное отношение Черча B</b></dt>
            <dd>Мера относительного размера апекса: B = sin(π/√(m²+n²)). Связано с плотностью упаковки.</dd>
            <dt><b>Отношение площадей Ричардса A</b></dt>
            <dd>A = 1/(2 ln R). Характеризует отношение площади апекса к площади примордия.</dd>
            <dt><b>Круговые числа u, v</b></dt>
            <dd>Целые числа, ближайшие к nd и md соответственно. Удовлетворяют соотношению nu - mv = ±1 и определяют интервал, в котором лежит угол расхождения.</dd>
            <dt><b>Последовательности нормального и аномального филлотаксиса</b></dt>
            <dd>Нормальный филлотаксис: J⟨1, t, t+1, 2t+1, 3t+2, …⟩ с углом 360/(J(t+1/τ)). Аномальный: ⟨2, 2t+1, 2t+3, 4t+4, …⟩ с углом 360/(J(2+1/(t+1/τ))). Параметр t и парность J определяют конкретный тип.</dd>
            <dt><b>Равномерность распределения U</b></dt>
            <dd>Метрика, показывающая, насколько равноудалены элементы друг от друга. Вычисляется как 1 - CV, где CV – коэффициент вариации расстояний до ближайшего соседа. Чем ближе к 1, тем равномернее.</dd>
            <dt><b>Компактность C</b></dt>
            <dd>Отношение площади выпуклой оболочки точек к площади круга, радиус которого равен максимальному расстоянию от центра. Показывает, насколько форма близка к кругу. Для вытянутых структур мала.</dd>
            <dt><b>Интегральная оптимальность</b></dt>
            <dd>Среднее арифметическое равномерности и компактности. Комплексная характеристика качества конфигурации.</dd>
        </dl>
        <p><i>Все эти понятия взаимосвязаны и используются для количественной оценки оптимальности конфигурации. Золотой угол даёт максимум как равномерности, так и компактности.</i></p>
        """)
        layout.addWidget(text)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)


class GraphWindow(QWidget):
    def __init__(self, main_window, parent=None):
        super().__init__(parent)
        self.main = main_window
        self.setWindowTitle("Интегральная оптимальность от угла")
        self.resize(800, 500)
        self.setWindowFlags(Qt.WindowType.Window)

        self.settings = QSettings("Phyllotaxis", "GraphWindow")
        self.restoreGeometry(self.settings.value("geometry", b""))

        layout = QVBoxLayout(self)

        self.plot_widget = pg.PlotWidget(title="Интегральная оптимальность")
        self.plot_widget.setLabel('left', 'Оптимальность')
        self.plot_widget.setLabel('bottom', 'Угол d (°)')
        self.plot_widget.showGrid(x=True, y=True)
        self.curve = self.plot_widget.plot(pen=pg.mkPen(color=ACCENT_ORANGE, width=2))
        self.vline = pg.InfiniteLine(pos=GOLDEN_ANGLE, angle=90, pen=pg.mkPen(color=ACCENT_RED, width=1, style=Qt.PenStyle.DashLine))
        self.plot_widget.addItem(self.vline)

        layout.addWidget(self.plot_widget)

        self.btn_recalc = QPushButton("Обновить график")
        self.btn_recalc.clicked.connect(self.update_graph)
        layout.addWidget(self.btn_recalc)

        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.update_graph)

        self.main.angle_slider.valueChanged.connect(self.on_param_changed)
        self.main.points_slider.valueChanged.connect(self.on_param_changed)
        self.main.growth_slider.valueChanged.connect(self.on_param_changed)
        self.main.noise_slider.valueChanged.connect(self.on_param_changed)
        self.main.gamma_slider.valueChanged.connect(self.on_param_changed)
        self.main.seq_type_combo.currentTextChanged.connect(self.on_param_changed)
        self.main.j_spin.valueChanged.connect(self.on_param_changed)
        self.main.t_spin.valueChanged.connect(self.on_param_changed)
        self.main.plant_combo.currentTextChanged.connect(self.on_param_changed)

        self.update_graph()

    def on_param_changed(self):
        self.timer.start(500)

    def update_graph(self):
        angles = np.arange(0, 181, 1)
        integrals = []
        plant = self.main.canvas.current_plant
        n_points = self.main.canvas.n_points
        growth_power = self.main.canvas.growth_power
        base_scale = self.main.canvas.base_scale
        gamma = self.main.canvas.gamma
        repeats = 5

        for a in angles:
            total_u = 0
            total_c = 0
            for r in range(repeats):
                np.random.seed(42 + r)
                x, y, _ = plant.generate_points(n_points, a, base_scale,
                                                power=growth_power, noise_level=0, gamma=gamma)
                if len(x) < 5:
                    total_u += 0
                    total_c += 0
                else:
                    u = MainWindow.calculate_uniformity(x, y)
                    c = MainWindow.calculate_compactness(x, y)
                    total_u += u
                    total_c += c
            u_avg = total_u / repeats
            c_avg = total_c / repeats
            integrals.append((u_avg + c_avg) / 2)

        smoothed = np.convolve(integrals, np.ones(3)/3, mode='same')
        smoothed[0] = integrals[0]
        smoothed[-1] = integrals[-1]
        self.curve.setData(angles, smoothed)
        self.vline.setPos(self.main.canvas.angle)

    def closeEvent(self, event):
        self.settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)


class MathProofWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setVisible(True)
        self.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setMaximumHeight(250)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setStyleSheet(f"""
            background: white;
            padding: 8px;
            border-radius: 5px;
            border-left: 4px solid {ACCENT_PURPLE};
            font-size: 11px;
        """)

        self.scroll.setWidget(self.label)
        layout.addWidget(self.scroll)

    def update_proof(self, angle, uniformity, compactness, plant, extra_metrics):
        diff = abs(angle - GOLDEN_ANGLE)

        def best_rational_approx(ang):
            best_num, best_den = 0, 1
            best_diff = abs(ang / 360 - best_num / best_den)
            for num, den in zip(FIBONACCI[:-1], FIBONACCI[1:]):
                frac = num / den
                diff_frac = abs(ang / 360 - frac)
                if diff_frac < best_diff:
                    best_diff = diff_frac
                    best_num, best_den = num, den
            return f"{best_num}/{best_den}"

        approx = best_rational_approx(angle)
        num, den = map(int, approx.split('/'))
        idx_num = FIBONACCI.index(num) + 1 if num in FIBONACCI else '?'
        idx_den = FIBONACCI.index(den) + 1 if den in FIBONACCI else '?'

        text = "<b>МАТЕМАТИЧЕСКИЙ АНАЛИЗ</b><br>"
        text += f"τ = {GOLDEN_RATIO:.6f}<br>"
        text += f"Золотой угол = {GOLDEN_ANGLE:.4f}°<br>"
        text += f"Текущий угол d = {angle:.2f}° (отклонение {diff:.2f}°)<br>"
        text += f"Тип последовательности: {plant.sequence_type}, J={plant.J}, t={plant.t_param}<br>"
        text += f"Теоретический угол для этих параметров: {plant.theoretical_angle():.2f}°<br>"
        text += f"Приближение дробью Фибоначчи: {approx} (F<sub>{idx_num}</sub>/F<sub>{idx_den}</sub>)<br>"
        text += f"Точность приближения: {abs(angle/360 - num/den):.6f}<br>"
        text += f"Равномерность U = {uniformity:.3f}<br>"
        text += f"Компактность C = {compactness:.3f}<br>"
        text += f"Интегральная оптимальность = {(uniformity + compactness) / 2:.3f}<br>"
        text += f"Пластохронное отношение (ln R) = {extra_metrics['lnR']:.4f}<br>"
        text += f"Отношение Фибоначчи F<sub>k+1</sub>/F<sub>k</sub> = {extra_metrics['fib_ratio']:.6f}<br>"
        text += f"Вторичное расхождение (среднее) = {extra_metrics['secondary_div']:.4f}<br>"
        text += f"Круговые числа (приближённо): u = {extra_metrics['u']}, v = {extra_metrics['v']}<br>"
        text += f"Индекс Ричардса P.I. = {extra_metrics['richards_index']:.3f}<br>"
        text += f"Объёмное отношение Черча B = {extra_metrics['church_B']:.4f}<br>"
        text += f"Отношение площадей Ричардса A = {extra_metrics['richards_A']:.4f}<br>"

        if diff < 0.5:
            text += f"<span style='color:{ACCENT_GREEN};'>✓ Золотой угол — оптимальная упаковка</span>"
        elif diff < 5:
            text += f"<span style='color:{ACCENT_ORANGE};'>⚠ Близко к оптимуму, но упаковка хуже</span>"
        else:
            text += f"<span style='color:{ACCENT_RED};'>✗ Неоптимально, пустоты или перекрытия</span>"

        text += f"<br><span style='font-size:10px;'>{plant.description}</span>"
        self.label.setText(text)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Филлотаксис — исследование оптимальных конфигураций")
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.CustomizeWindowHint |
            Qt.WindowType.WindowCloseButtonHint |
            Qt.WindowType.WindowMinimizeButtonHint |
            Qt.WindowType.WindowMaximizeButtonHint
        )
        self.resize(1500, 820)

        self.settings = QSettings("Phyllotaxis", "MainWindow")
        self.restoreGeometry(self.settings.value("geometry", b""))

        self.setStyleSheet(self.get_stylesheet())

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setSpacing(20)
        main_layout.setContentsMargins(20, 20, 20, 20)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        left_panel = QWidget()
        left_panel.setMaximumWidth(450)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setSpacing(12)

        title = QLabel("ФИЛЛОТАКСИС")
        title.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        left_layout.addWidget(title)

        authors_btn = QPushButton("Об авторах")
        authors_btn.clicked.connect(self.show_authors)
        left_layout.addWidget(authors_btn)

        glossary_btn = QPushButton("Словарь терминов")
        glossary_btn.clicked.connect(self.show_glossary)
        left_layout.addWidget(glossary_btn)

        graph_btn = QPushButton("График интегральной оптимальности")
        graph_btn.clicked.connect(self.show_graph)
        left_layout.addWidget(graph_btn)

        approx_group = QGroupBox("Приближения золотого угла (дроби Фибоначчи)")
        approx_layout = QVBoxLayout()
        approx_text = "137.5/360° ≈ " + " ≈ ".join(APPROXIMATIONS[:6]) + "\n≈ " + " ≈ ".join(APPROXIMATIONS[6:])
        approx_label = QLabel(approx_text)
        approx_label.setWordWrap(True)
        approx_label.setStyleSheet(f"background: {LIGHT_BG}; padding: 8px; border-radius: 4px;")
        approx_layout.addWidget(approx_label)
        approx_group.setLayout(approx_layout)
        left_layout.addWidget(approx_group)

        plant_group = QGroupBox("Выбор растения")
        plant_layout = QVBoxLayout()
        self.plant_combo = QComboBox()
        self.plant_combo.addItems(PLANTS.keys())
        self.plant_combo.setFont(QFont("Segoe UI", 11))
        plant_layout.addWidget(self.plant_combo)
        self.plant_info = QLabel()
        self.plant_info.setWordWrap(True)
        self.plant_info.setStyleSheet(f"background: #f9f9f9; padding: 10px; border-left: 4px solid {ACCENT_BLUE}; border-radius: 4px;")
        plant_layout.addWidget(self.plant_info)
        plant_group.setLayout(plant_layout)
        left_layout.addWidget(plant_group)

        basic_group = QGroupBox("Основные параметры")
        basic_layout = QVBoxLayout()

        angle_layout = QHBoxLayout()
        angle_layout.addWidget(QLabel("Угол d (°):"))
        self.angle_slider = QSlider(Qt.Orientation.Horizontal)
        self.angle_slider.setRange(0, 1800)
        self.angle_slider.setValue(int(GOLDEN_ANGLE * 10))
        self.angle_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.angle_slider.setTickInterval(100)
        angle_layout.addWidget(self.angle_slider)
        self.angle_label = QLabel(f"{GOLDEN_ANGLE:.1f}°")
        self.angle_label.setMinimumWidth(70)
        self.angle_label.setStyleSheet(f"font-weight: bold; color: {ACCENT_BLUE};")
        angle_layout.addWidget(self.angle_label)
        basic_layout.addLayout(angle_layout)

        points_layout = QHBoxLayout()
        points_layout.addWidget(QLabel("Количество:"))
        self.points_slider = QSlider(Qt.Orientation.Horizontal)
        self.points_slider.setRange(50, 1000)
        self.points_slider.setValue(500)
        self.points_slider.setTickInterval(50)
        points_layout.addWidget(self.points_slider)
        self.points_label = QLabel("500")
        self.points_label.setMinimumWidth(70)
        self.points_label.setStyleSheet(f"font-weight: bold; color: {ACCENT_BLUE};")
        points_layout.addWidget(self.points_label)
        basic_layout.addLayout(points_layout)

        size_layout = QHBoxLayout()
        size_layout.addWidget(QLabel("Размер:"))
        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(2, 12)
        self.size_slider.setValue(4)
        self.size_slider.setTickInterval(1)
        size_layout.addWidget(self.size_slider)
        self.size_label = QLabel("4")
        self.size_label.setMinimumWidth(70)
        self.size_label.setStyleSheet(f"font-weight: bold; color: {ACCENT_BLUE};")
        size_layout.addWidget(self.size_label)
        basic_layout.addLayout(size_layout)

        basic_group.setLayout(basic_layout)
        left_layout.addWidget(basic_group)

        seq_group = QGroupBox("Параметры последовательности")
        seq_layout = QVBoxLayout()

        seq_type_layout = QHBoxLayout()
        seq_type_layout.addWidget(QLabel("Тип:"))
        self.seq_type_combo = QComboBox()
        self.seq_type_combo.addItems(["normal", "anomalous"])
        self.seq_type_combo.setCurrentText("normal")
        seq_type_layout.addWidget(self.seq_type_combo)
        seq_layout.addLayout(seq_type_layout)

        j_layout = QHBoxLayout()
        j_layout.addWidget(QLabel("Парность J:"))
        self.j_spin = QSpinBox()
        self.j_spin.setRange(1, 5)
        self.j_spin.setValue(1)
        j_layout.addWidget(self.j_spin)
        seq_layout.addLayout(j_layout)

        t_layout = QHBoxLayout()
        t_layout.addWidget(QLabel("Параметр t:"))
        self.t_spin = QSpinBox()
        self.t_spin.setRange(2, 20)
        self.t_spin.setValue(2)
        t_layout.addWidget(self.t_spin)
        seq_layout.addLayout(t_layout)

        theo_angle_btn = QPushButton("Установить теоретический угол")
        theo_angle_btn.clicked.connect(self.set_theoretical_angle)
        seq_layout.addWidget(theo_angle_btn)

        gamma_layout = QHBoxLayout()
        gamma_layout.addWidget(QLabel("Угол γ (°):"))
        self.gamma_slider = QSlider(Qt.Orientation.Horizontal)
        self.gamma_slider.setRange(0, 1800)
        self.gamma_slider.setValue(900)
        self.gamma_slider.setTickInterval(100)
        gamma_layout.addWidget(self.gamma_slider)
        self.gamma_label = QLabel("90.0°")
        self.gamma_label.setMinimumWidth(50)
        self.gamma_label.setStyleSheet(f"font-weight: bold; color: {ACCENT_BLUE};")
        gamma_layout.addWidget(self.gamma_label)
        seq_layout.addLayout(gamma_layout)

        seq_group.setLayout(seq_layout)
        left_layout.addWidget(seq_group)

        adv_group = QGroupBox("Дополнительные параметры")
        adv_layout = QVBoxLayout()

        growth_layout = QHBoxLayout()
        growth_layout.addWidget(QLabel("Закон роста (n^x):"))
        self.growth_slider = QSlider(Qt.Orientation.Horizontal)
        self.growth_slider.setRange(20, 80)
        self.growth_slider.setValue(50)
        self.growth_slider.setTickInterval(10)
        growth_layout.addWidget(self.growth_slider)
        self.growth_label = QLabel("0.50")
        self.growth_label.setMinimumWidth(50)
        growth_layout.addWidget(self.growth_label)
        adv_layout.addLayout(growth_layout)

        noise_layout = QHBoxLayout()
        noise_layout.addWidget(QLabel("Вариабельность:"))
        self.noise_slider = QSlider(Qt.Orientation.Horizontal)
        self.noise_slider.setRange(0, 50)
        self.noise_slider.setValue(0)
        self.noise_slider.setTickInterval(10)
        noise_layout.addWidget(self.noise_slider)
        self.noise_label = QLabel("0.00")
        self.noise_label.setMinimumWidth(50)
        noise_layout.addWidget(self.noise_label)
        adv_layout.addLayout(noise_layout)

        self.contour_check = QCheckBox("Показать контур")
        adv_layout.addWidget(self.contour_check)

        color_layout = QHBoxLayout()
        color_layout.addWidget(QLabel("Цветовая схема:"))
        self.color_combo = QComboBox()
        self.color_combo.addItems(["Стандартная", "Градиент", "Монохром"])
        color_layout.addWidget(self.color_combo)
        adv_layout.addLayout(color_layout)

        adv_group.setLayout(adv_layout)
        left_layout.addWidget(adv_group)

        spiral_group = QGroupBox("Спирали Фибоначчи (парастихи)")
        spiral_layout = QVBoxLayout()

        self.show_spirals_check = QCheckBox("Показать спирали")
        self.show_spirals_check.setChecked(True)
        spiral_layout.addWidget(self.show_spirals_check)

        spiral_choice = QHBoxLayout()
        spiral_choice.addWidget(QLabel("Левая (m):"))
        self.left_spiral_combo = QComboBox()
        self.left_spiral_combo.addItems([str(f) for f in FIBONACCI if f >= 5])
        self.left_spiral_combo.setCurrentText("34")
        spiral_choice.addWidget(self.left_spiral_combo)
        spiral_choice.addWidget(QLabel("Правая (n):"))
        self.right_spiral_combo = QComboBox()
        self.right_spiral_combo.addItems([str(f) for f in FIBONACCI if f >= 5])
        self.right_spiral_combo.setCurrentText("55")
        spiral_choice.addWidget(self.right_spiral_combo)
        spiral_layout.addLayout(spiral_choice)

        self.show_third_spiral_check = QCheckBox("Показать третье семейство")
        self.show_third_spiral_check.setChecked(False)
        spiral_layout.addWidget(self.show_third_spiral_check)

        self.show_genetic_spiral_check = QCheckBox("Показать генетическую спираль")
        self.show_genetic_spiral_check.setChecked(False)
        spiral_layout.addWidget(self.show_genetic_spiral_check)

        spiral_group.setLayout(spiral_layout)
        left_layout.addWidget(spiral_group)

        angle_preset_group = QGroupBox("Быстрый выбор угла")
        angle_preset_layout = QHBoxLayout()
        self.golden_btn = QPushButton("Золотой 137.5°")
        angle_preset_layout.addWidget(self.golden_btn)
        self.lucas_btn = QPushButton("Люка 99.5°")
        angle_preset_layout.addWidget(self.lucas_btn)
        self.secondary_btn = QPushButton("78°")
        angle_preset_layout.addWidget(self.secondary_btn)
        self.anomalous_btn = QPushButton("151°")
        angle_preset_layout.addWidget(self.anomalous_btn)
        angle_preset_group.setLayout(angle_preset_layout)
        left_layout.addWidget(angle_preset_group)

        btn_layout = QHBoxLayout()
        self.compare_btn = QPushButton("Сравнить конфигурации")
        btn_layout.addWidget(self.compare_btn)
        self.save_btn = QPushButton("Сохранить PNG")
        self.save_btn.setStyleSheet(f"background: {ACCENT_GREEN}; color: white;")
        btn_layout.addWidget(self.save_btn)
        left_layout.addLayout(btn_layout)

        left_layout.addStretch()
        self.scroll_area.setWidget(left_panel)

        center_panel = QWidget()
        center_layout = QVBoxLayout(center_panel)
        center_layout.setSpacing(10)

        self.canvas = PhyllotaxisCanvas()
        center_layout.addWidget(self.canvas, 0, Qt.AlignmentFlag.AlignCenter)

        self.show_proof_check = QCheckBox("Показать математический анализ")
        self.show_proof_check.setChecked(True)
        self.show_proof_check.setStyleSheet("padding-left: 5px; font-weight: bold;")
        self.show_proof_check.toggled.connect(self.toggle_math_proof)
        center_layout.addWidget(self.show_proof_check, 0, Qt.AlignmentFlag.AlignLeft)

        self.math_proof = MathProofWidget()
        center_layout.addWidget(self.math_proof)

        main_layout.addWidget(self.scroll_area)
        main_layout.addWidget(center_panel, 1)

        self.plant_combo.currentTextChanged.connect(self.on_plant_changed)
        self.angle_slider.valueChanged.connect(self.on_angle_changed)
        self.points_slider.valueChanged.connect(self.on_points_changed)
        self.size_slider.valueChanged.connect(self.on_size_changed)
        self.growth_slider.valueChanged.connect(self.on_growth_changed)
        self.noise_slider.valueChanged.connect(self.on_noise_changed)
        self.gamma_slider.valueChanged.connect(self.on_gamma_changed)
        self.contour_check.stateChanged.connect(self.on_contour_changed)
        self.color_combo.currentTextChanged.connect(self.on_color_changed)
        self.show_spirals_check.stateChanged.connect(self.on_spirals_toggled)
        self.left_spiral_combo.currentTextChanged.connect(self.on_left_spiral_changed)
        self.right_spiral_combo.currentTextChanged.connect(self.on_right_spiral_changed)
        self.show_third_spiral_check.stateChanged.connect(self.on_third_spiral_toggled)
        self.show_genetic_spiral_check.stateChanged.connect(self.on_genetic_spiral_toggled)
        self.seq_type_combo.currentTextChanged.connect(self.on_seq_type_changed)
        self.j_spin.valueChanged.connect(self.on_j_changed)
        self.t_spin.valueChanged.connect(self.on_t_changed)
        self.golden_btn.clicked.connect(lambda: self.angle_slider.setValue(int(GOLDEN_ANGLE * 10)))
        self.lucas_btn.clicked.connect(lambda: self.angle_slider.setValue(int(LUCAS_ANGLE * 10)))
        self.secondary_btn.clicked.connect(lambda: self.angle_slider.setValue(int(SECONDARY_ANGLE * 10)))
        self.anomalous_btn.clicked.connect(lambda: self.angle_slider.setValue(int(ANOMALOUS_ANGLE * 10)))
        self.compare_btn.clicked.connect(self.on_compare_clicked)
        self.save_btn.clicked.connect(self.on_save_clicked)

        self.graph_window = None
        self.on_plant_changed(self.plant_combo.currentText())
        self.update_analysis()

    def closeEvent(self, event):
        self.settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)

    def get_stylesheet(self):
        return f"""
        QWidget {{
            color: {DARK_TEXT};
            background-color: #fafafa;
            font-family: 'Segoe UI', 'Arial', sans-serif;
        }}
        QGroupBox {{
            font-weight: bold;
            border: 1px solid #bdc3c7;
            border-radius: 6px;
            margin-top: 10px;
            padding-top: 10px;
            color: {DARK_TEXT};
            background-color: white;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 8px 0 8px;
            background-color: white;
        }}
        QComboBox {{
            padding: 6px;
            border: 1px solid #bdc3c7;
            border-radius: 4px;
            background: white;
            color: {DARK_TEXT};
            min-height: 20px;
        }}
        QComboBox QAbstractItemView {{
            color: {DARK_TEXT};
            background-color: white;
            selection-background-color: {ACCENT_BLUE};
            selection-color: white;
            border: 1px solid #bdc3c7;
        }}
        QSlider::groove:horizontal {{
            height: 8px;
            background: #d0d0d0;
            border-radius: 4px;
        }}
        QSlider::handle:horizontal {{
            background: {ACCENT_BLUE};
            width: 20px;
            margin: -6px 0;
            border-radius: 10px;
            height: 20px;
        }}
        QSlider::handle:horizontal:hover {{
            background: #2980b9;
        }}
        QCheckBox {{
            color: {DARK_TEXT};
            spacing: 6px;
        }}
        QCheckBox::indicator {{
            width: 18px;
            height: 18px;
        }}
        QLabel {{
            color: {DARK_TEXT};
        }}
        QPushButton {{
            color: white;
            background: {ACCENT_BLUE};
            border: none;
            padding: 8px 12px;
            border-radius: 5px;
            font-weight: bold;
        }}
        QPushButton:hover {{
            background: #2980b9;
        }}
        QScrollArea {{
            border: none;
            background-color: transparent;
        }}
        """

    def show_authors(self):
        dlg = AuthorsDialog(self)
        dlg.exec()

    def show_glossary(self):
        dlg = GlossaryDialog(self)
        dlg.exec()

    def show_graph(self):
        if self.graph_window is None:
            self.graph_window = GraphWindow(self)
        self.graph_window.show()
        self.graph_window.raise_()

    def toggle_math_proof(self, checked):
        self.math_proof.setVisible(checked)

    def on_plant_changed(self, name):
        self.canvas.set_plant(name)
        plant = PLANTS[name]
        info = f"<b>{plant.name}</b> <i>({plant.latin})</i><br>{plant.description}"
        self.plant_info.setText(info)
        self.growth_slider.setValue(int(plant.growth_power * 100))
        self.noise_slider.setValue(int(plant.noise * 100))
        self.gamma_slider.setValue(int(plant.gamma * 10))
        self.seq_type_combo.setCurrentText(plant.sequence_type)
        self.j_spin.setValue(plant.J)
        self.t_spin.setValue(plant.t_param)
        if len(plant.spirals) >= 2:
            self.left_spiral_combo.setCurrentText(str(plant.spirals[0]))
            self.right_spiral_combo.setCurrentText(str(plant.spirals[1]))
            self.canvas.spiral_left = plant.spirals[0]
            self.canvas.spiral_right = plant.spirals[1]
        if len(plant.spirals) >= 3:
            self.canvas.third_spiral_value = plant.spirals[2]
        self.update_analysis()
        if self.graph_window:
            self.graph_window.on_param_changed()

    def on_angle_changed(self):
        val = self.angle_slider.value() / 10.0
        self.angle_label.setText(f"{val:.1f}°")
        self.canvas.angle = val
        self.canvas.invalidate_cache()
        self.canvas.update()
        self.update_analysis()
        if self.graph_window:
            self.graph_window.vline.setPos(val)

    def on_points_changed(self):
        val = self.points_slider.value()
        self.points_label.setText(str(val))
        self.canvas.n_points = val
        self.canvas.invalidate_cache()
        self.canvas.update()
        self.update_analysis()
        if self.graph_window:
            self.graph_window.on_param_changed()

    def on_size_changed(self):
        val = self.size_slider.value()
        self.size_label.setText(str(val))
        self.canvas.point_size = val
        self.canvas.update()

    def on_growth_changed(self):
        val = self.growth_slider.value() / 100.0
        self.growth_label.setText(f"{val:.2f}")
        self.canvas.growth_power = val
        self.canvas.invalidate_cache()
        self.canvas.update()
        self.update_analysis()
        if self.graph_window:
            self.graph_window.on_param_changed()

    def on_noise_changed(self):
        val = self.noise_slider.value() / 100.0
        self.noise_label.setText(f"{val:.2f}")
        self.canvas.noise_level = val
        self.canvas.invalidate_cache()
        self.canvas.update()
        self.update_analysis()
        if self.graph_window:
            self.graph_window.on_param_changed()

    def on_gamma_changed(self):
        val = self.gamma_slider.value() / 10.0
        self.gamma_label.setText(f"{val:.1f}°")
        self.canvas.gamma = val
        self.canvas.current_plant.gamma = val
        self.canvas.invalidate_cache()
        self.canvas.update()
        self.update_analysis()
        if self.graph_window:
            self.graph_window.on_param_changed()

    def on_contour_changed(self):
        self.canvas.show_contour = self.contour_check.isChecked()
        self.canvas.update()

    def on_color_changed(self, text):
        mapping = {'Стандартная': 'default', 'Градиент': 'gradient', 'Монохром': 'monochrome'}
        self.canvas.color_scheme = mapping.get(text, 'default')
        self.canvas.update()

    def on_spirals_toggled(self):
        self.canvas.show_spirals = self.show_spirals_check.isChecked()
        self.canvas.update()

    def on_left_spiral_changed(self, text):
        self.canvas.spiral_left = int(text)
        self.canvas.update()

    def on_right_spiral_changed(self, text):
        self.canvas.spiral_right = int(text)
        self.canvas.update()

    def on_third_spiral_toggled(self):
        self.canvas.show_third_spiral = self.show_third_spiral_check.isChecked()
        self.canvas.update()

    def on_genetic_spiral_toggled(self):
        self.canvas.show_genetic_spiral = self.show_genetic_spiral_check.isChecked()
        self.canvas.update()

    def on_seq_type_changed(self, text):
        self.canvas.sequence_type = text
        self.canvas.current_plant.sequence_type = text
        self.canvas.invalidate_cache()
        self.canvas.update()
        self.update_analysis()
        if self.graph_window:
            self.graph_window.on_param_changed()

    def on_j_changed(self, val):
        self.canvas.J = val
        self.canvas.current_plant.J = val
        self.canvas.invalidate_cache()
        self.canvas.update()
        self.update_analysis()
        if self.graph_window:
            self.graph_window.on_param_changed()

    def on_t_changed(self, val):
        self.canvas.t_param = val
        self.canvas.current_plant.t_param = val
        self.canvas.invalidate_cache()
        self.canvas.update()
        self.update_analysis()
        if self.graph_window:
            self.graph_window.on_param_changed()

    def set_theoretical_angle(self):
        plant = self.canvas.current_plant
        theo = plant.theoretical_angle()
        self.angle_slider.setValue(int(theo * 10))

    def on_save_clicked(self):
        pixmap = self.canvas.grab()
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить PNG", "", "PNG Image (*.png)")
        if path:
            pixmap.save(path)

    @staticmethod
    def calculate_uniformity(x, y):
        if len(x) < 5:
            return 0.0
        try:
            points = np.column_stack((x, y))
            tree = KDTree(points)
            distances, _ = tree.query(points, k=2)
            min_dists = distances[:, 1]
            mean_dist = np.mean(min_dists)
            std_dist = np.std(min_dists)
            if mean_dist > 0:
                cv = std_dist / mean_dist
                return max(0.0, min(1.0, 1 - cv))
            else:
                return 0.0
        except:
            return 0.0

    @staticmethod
    def calculate_compactness(x, y):
        """Компактность: отношение площади выпуклой оболочки к площади круга с радиусом, равным максимальному расстоянию от центра."""
        if len(x) < 5:
            return 0.0
        try:
            points = np.column_stack((x, y))
            hull = ConvexHull(points)
            area = hull.volume
            if area <= 0:
                return 0.0
            r_max = np.max(np.sqrt(x**2 + y**2))
            if r_max == 0:
                return 0.0
            circle_area = np.pi * r_max**2
            compactness = area / circle_area
            return max(0.0, min(1.0, compactness))
        except:
            return 0.0

    @staticmethod
    def best_rational_approx(angle):
        best_num, best_den = 0, 1
        best_diff = abs(angle / 360 - best_num / best_den)
        for num, den in zip(FIBONACCI[:-1], FIBONACCI[1:]):
            frac = num / den
            diff = abs(angle / 360 - frac)
            if diff < best_diff:
                best_diff = diff
                best_num, best_den = num, den
        return f"{best_num}/{best_den}"

    @staticmethod
    def compute_extra_metrics(x, y, angle):
        n = len(x)
        if n < 2:
            return {
                'lnR': 0.0,
                'fib_ratio': 0.0,
                'secondary_div': 0.0,
                'u': 0,
                'v': 0,
                'richards_index': 0.0,
                'church_B': 0.0,
                'richards_A': 0.0
            }

        r_vals = np.sqrt(x**2 + y**2)
        sorted_idx = np.argsort(r_vals)
        if len(sorted_idx) >= 2:
            r1 = r_vals[sorted_idx[0]]
            r2 = r_vals[sorted_idx[1]]
            lnR = np.log(r2 / r1) if r1 > 0 else 0.0
        else:
            lnR = 0.0

        angle_frac = angle / 360.0
        best_num, best_den = 0, 1
        best_diff = abs(angle_frac - best_num/best_den)
        for num, den in zip(FIBONACCI[:-1], FIBONACCI[1:]):
            frac = num / den
            diff = abs(angle_frac - frac)
            if diff < best_diff:
                best_diff = diff
                best_num, best_den = num, den

        fib_ratio = best_den / best_num if best_num != 0 else 0

        u = best_num
        v = best_den - best_num if best_den > best_num else 0

        if lnR != 0:
            richards_index = 0.379 - 2.3925 * np.log10(lnR)
        else:
            richards_index = 0.0

        church_B = np.sin(np.pi / np.sqrt(u**2 + v**2)) if u**2+v**2 > 0 else 0
        richards_A = 1.0 / (2 * lnR) if lnR != 0 else 0

        return {
            'lnR': lnR,
            'fib_ratio': fib_ratio,
            'secondary_div': angle_frac,
            'u': u,
            'v': v,
            'richards_index': richards_index,
            'church_B': church_B,
            'richards_A': richards_A
        }

    def update_analysis(self):
        x, y, _ = self.canvas.get_points()
        uniformity = self.calculate_uniformity(x, y)
        compactness = self.calculate_compactness(x, y)
        extra = self.compute_extra_metrics(x, y, self.canvas.angle)
        self.math_proof.update_proof(
            self.canvas.angle,
            uniformity,
            compactness,
            self.canvas.current_plant,
            extra
        )

    def on_compare_clicked(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Сравнение конфигураций")
        dialog.setMinimumSize(950, 550)
        dialog.setStyleSheet(self.get_stylesheet())

        layout = QVBoxLayout(dialog)
        title = QLabel("Сравнение эффективности разных углов")
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        angles = [GOLDEN_ANGLE, 90.0, 180.0, 45.0]
        names = ["Золотой угол (137.5°)", "90° — квадратная решётка",
                 "180° — радиальные лучи", "45° — сильное перекрытие"]

        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(10)

        plant = self.canvas.current_plant

        for i, (angle, name) in enumerate(zip(angles, names)):
            lbl = QLabel(name)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("font-weight: bold; background: #ecf0f1; padding: 6px; border-radius: 3px;")
            grid.addWidget(lbl, 0, i)

            pix = QPixmap(180, 180)
            pix.fill(Qt.GlobalColor.white)
            painter = QPainter(pix)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            x, y, _ = plant.generate_points(300, angle, plant.base_scale,
                                            power=plant.growth_power, noise_level=0, gamma=plant.gamma)
            cx, cy = 90, 90
            if len(x) > 0:
                maxc = max(abs(x).max(), abs(y).max())
                sf = 70 / maxc if maxc > 0 else 1
            else:
                sf = 1

            for xi, yi in zip(x, y):
                px = int(cx + xi * sf)
                py = int(cy + yi * sf)
                if 0 <= px < 180 and 0 <= py < 180:
                    painter.setBrush(QBrush(QColor(80, 80, 80)))
                    painter.setPen(QPen(Qt.GlobalColor.black, 0.5))
                    painter.drawEllipse(px - 2, py - 2, 4, 4)
            painter.end()

            pix_lbl = QLabel()
            pix_lbl.setPixmap(pix)
            grid.addWidget(pix_lbl, 1, i)

            diff = abs(angle - GOLDEN_ANGLE)
            if diff < 0.5:
                score = "ИДЕАЛЬНО"
                scolor = ACCENT_GREEN
            elif diff < 10:
                score = "ХОРОШО"
                scolor = ACCENT_GREEN
            elif diff < 30:
                score = "УДОВЛЕТВОРИТЕЛЬНО"
                scolor = ACCENT_ORANGE
            else:
                score = "ПЛОХО"
                scolor = ACCENT_RED

            score_lbl = QLabel(score)
            score_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            score_lbl.setStyleSheet(f"color: {scolor}; font-weight: bold;")
            grid.addWidget(score_lbl, 2, i)

        layout.addLayout(grid)

        conclusion = QLabel(
            "<b>ВЫВОД:</b> Только угол 137.5° (золотое сечение) обеспечивает "
            "равномерное заполнение без пустот и перекрытий. "
            "Это универсальный оптимум, подтверждённый математически и наблюдениями в природе."
        )
        conclusion.setWordWrap(True)
        conclusion.setStyleSheet(
            f"background: #e8f5e9; padding: 15px; border-left: 5px solid {ACCENT_GREEN}; border-radius: 5px; margin-top: 10px;"
        )
        layout.addWidget(conclusion)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(dialog.accept)
        layout.addWidget(close_btn)
        dialog.exec()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
