import sys
import os
import cv2
import numpy as np
from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

MIN_MATCH_COUNT = 2

class ImageLabel(QLabel):
    """自定义图像标签，支持鼠标框选"""
    mouse_pressed = pyqtSignal(QPoint)
    mouse_moved = pyqtSignal(QPoint)
    mouse_released = pyqtSignal(QPoint)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("border: 1px solid gray;")
        
    def mousePressEvent(self, event):
        """鼠标按下事件"""
        if event.button() == Qt.LeftButton:
            self.mouse_pressed.emit(event.pos())
        super().mousePressEvent(event)
    
    def mouseMoveEvent(self, event):
        """鼠标移动事件"""
        self.mouse_moved.emit(event.pos())
        super().mouseMoveEvent(event)
    
    def mouseReleaseEvent(self, event):
        """鼠标释放事件"""
        if event.button() == Qt.LeftButton:
            self.mouse_released.emit(event.pos())
        super().mouseReleaseEvent(event)


class TemplateMatcherApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("模板匹配器 - PyQt版")
        self.setGeometry(100, 100, 1200, 800)
        
        # 变量初始化
        self.templates = []  # 模板列表 [(name, image), ...]
        self.current_template = None
        self.original_image = None
        self.displayed_pixmap = None  # 显示的缩放后的图像
        self.selected_rect = None  # (x1, y1, x2, y2) in original image
        self.is_selecting = False
        self.start_point_label = QPoint()  # 在label内的坐标
        
        # 创建主窗口部件
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        
        # 创建布局
        self.main_layout = QHBoxLayout(self.central_widget)
        
        # 左侧面板：模板管理
        self.left_panel = QWidget()
        self.left_panel.setFixedWidth(250)
        self.left_layout = QVBoxLayout(self.left_panel)
        
        # 模板列表
        self.template_list_label = QLabel("模板列表:")
        self.left_layout.addWidget(self.template_list_label)
        
        self.template_list = QListWidget()
        self.template_list.itemClicked.connect(self.on_template_selected)
        self.left_layout.addWidget(self.template_list)
        
        # 模板操作按钮
        self.btn_create_template = QPushButton("从图片框选创建模板")
        self.btn_create_template.clicked.connect(self.create_template_from_selection)
        self.left_layout.addWidget(self.btn_create_template)
        
        self.btn_save_template = QPushButton("保存当前模板")
        self.btn_save_template.clicked.connect(self.save_current_template)
        self.left_layout.addWidget(self.btn_save_template)
        
        self.btn_delete_template = QPushButton("删除选中模板")
        self.btn_delete_template.clicked.connect(self.delete_selected_template)
        self.left_layout.addWidget(self.btn_delete_template)
        
        # 图片操作按钮
        self.btn_open_image = QPushButton("打开图片")
        self.btn_open_image.clicked.connect(self.open_image)
        self.left_layout.addWidget(self.btn_open_image)
        
        self.btn_load_example = QPushButton("加载示例图片")
        self.btn_load_example.clicked.connect(self.load_example)
        self.left_layout.addWidget(self.btn_load_example)
        
        self.btn_match = QPushButton("开始匹配")
        self.btn_match.clicked.connect(self.start_matching)
        self.btn_match.setStyleSheet("background-color: blue; color: white; font-weight: bold;")
        self.left_layout.addWidget(self.btn_match)
        
        # 右侧面板：图片显示和模板预览
        self.right_panel = QWidget()
        self.right_layout = QVBoxLayout(self.right_panel)
        
        # 图片显示区域
        self.image_label = ImageLabel()
        self.image_label.mouse_pressed.connect(self.start_selection)
        self.image_label.mouse_moved.connect(self.update_selection)
        self.image_label.mouse_released.connect(self.end_selection)
        self.right_layout.addWidget(self.image_label)
        
        # 底部状态条
        self.status_bar = self.statusBar()
        
        # 右上角模板预览窗口
        self.template_preview = QLabel()
        self.template_preview.setFixedSize(200, 200)
        self.template_preview.setStyleSheet("border: 1px solid gray;")
        self.template_preview.setAlignment(Qt.AlignCenter)
        
        # 将左侧面板和右侧面板添加到主布局
        self.main_layout.addWidget(self.left_panel)
        self.main_layout.addWidget(self.right_panel)
        
        # 将模板预览窗口添加到右上角
        self.template_preview.setParent(self)
        self.template_preview.move(self.width() - 220, 20)
        
        # 调整窗口大小时更新模板预览位置
        
    def resizeEvent(self, event):
        """窗口大小改变时更新模板预览位置"""
        self.template_preview.move(self.width() - 220, 20)
        super().resizeEvent(event)
        
    def open_image(self):
        """打开图片"""
        file_path, _ = QFileDialog.getOpenFileName(self, "选择图片", ".", "图像文件 (*.jpg *.jpeg *.png *.bmp)")
        if file_path:
            self.original_image = cv2.imread(file_path)
            self.display_image(self.original_image)
            self.status_bar.showMessage(f"已打开图片: {os.path.basename(file_path)}")
    
    def display_image(self, image, scale=1.0):
        """在界面上显示图片"""
        if image is None:
            return
            
        # 将OpenCV图像转换为Qt图像
        height, width, channel = image.shape
        bytesPerLine = 3 * width
        qImg = QImage(image.data, width, height, bytesPerLine, QImage.Format_RGB888).rgbSwapped()
        
        # 缩放图像以适应显示区域
        label_width = self.image_label.width()
        label_height = self.image_label.height()
        
        # 创建缩放后的Pixmap
        scaled_pixmap = QPixmap.fromImage(qImg).scaled(
            label_width, label_height, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        
        self.displayed_pixmap = scaled_pixmap  # 保存显示的pixmap
        self.image_label.setPixmap(scaled_pixmap)
    
    def start_selection(self, pos):
        """开始框选模板"""
        if self.original_image is None:
            QMessageBox.warning(self, "警告", "请先打开一张图片！")
            return
            
        if self.displayed_pixmap is None:
            return
            
        self.is_selecting = True
        self.start_point_label = pos
        self.selected_rect = None
        self.status_bar.showMessage("正在框选模板区域...")
    
    def update_selection(self, pos):
        """更新框选区域"""
        if not self.is_selecting or self.original_image is None or self.displayed_pixmap is None:
            return
            
        # 创建临时图像用于显示框选
        temp_image = self.original_image.copy()
        
        # 获取原始图像尺寸
        img_height, img_width, _ = temp_image.shape
        
        # 获取显示的pixmap尺寸
        pixmap_width = self.displayed_pixmap.width()
        pixmap_height = self.displayed_pixmap.height()
        
        # 获取label尺寸
        label_width = self.image_label.width()
        label_height = self.image_label.height()
        
        # 计算图像在label中的实际位置（因为是居中显示）
        x_offset = (label_width - pixmap_width) // 2
        y_offset = (label_height - pixmap_height) // 2
        
        # 计算缩放比例
        scale_x = img_width / pixmap_width
        scale_y = img_height / pixmap_height
        
        # 转换为pixmap内的坐标
        pixmap_x1 = self.start_point_label.x() - x_offset
        pixmap_y1 = self.start_point_label.y() - y_offset
        pixmap_x2 = pos.x() - x_offset
        pixmap_y2 = pos.y() - y_offset
        
        # 确保坐标在pixmap范围内
        pixmap_x1 = max(0, min(pixmap_width, pixmap_x1))
        pixmap_y1 = max(0, min(pixmap_height, pixmap_y1))
        pixmap_x2 = max(0, min(pixmap_width, pixmap_x2))
        pixmap_y2 = max(0, min(pixmap_height, pixmap_y2))
        
        # 转换为原始图像坐标
        x1 = int(pixmap_x1 * scale_x)
        y1 = int(pixmap_y1 * scale_y)
        x2 = int(pixmap_x2 * scale_x)
        y2 = int(pixmap_y2 * scale_y)
        
        # 绘制矩形框
        cv2.rectangle(temp_image, (x1, y1), (x2, y2), (0, 255, 0), 2)
        
        # 显示临时图像
        self.display_image(temp_image)
    
    def end_selection(self, pos):
        """结束框选并创建模板"""
        if not self.is_selecting or self.original_image is None or self.displayed_pixmap is None:
            return
            
        self.is_selecting = False
        
        # 获取原始图像尺寸
        img_height, img_width, _ = self.original_image.shape
        
        # 获取显示的pixmap尺寸
        pixmap_width = self.displayed_pixmap.width()
        pixmap_height = self.displayed_pixmap.height()
        
        # 获取label尺寸
        label_width = self.image_label.width()
        label_height = self.image_label.height()
        
        # 计算图像在label中的实际位置（因为是居中显示）
        x_offset = (label_width - pixmap_width) // 2
        y_offset = (label_height - pixmap_height) // 2
        
        # 计算缩放比例
        scale_x = img_width / pixmap_width
        scale_y = img_height / pixmap_height
        
        # 转换为pixmap内的坐标
        pixmap_x1 = self.start_point_label.x() - x_offset
        pixmap_y1 = self.start_point_label.y() - y_offset
        pixmap_x2 = pos.x() - x_offset
        pixmap_y2 = pos.y() - y_offset
        
        # 确保坐标在pixmap范围内
        pixmap_x1 = max(0, min(pixmap_width, pixmap_x1))
        pixmap_y1 = max(0, min(pixmap_height, pixmap_y1))
        pixmap_x2 = max(0, min(pixmap_width, pixmap_x2))
        pixmap_y2 = max(0, min(pixmap_height, pixmap_y2))
        
        # 转换为原始图像坐标
        x1 = int(min(pixmap_x1, pixmap_x2) * scale_x)
        y1 = int(min(pixmap_y1, pixmap_y2) * scale_y)
        x2 = int(max(pixmap_x1, pixmap_x2) * scale_x)
        y2 = int(max(pixmap_y1, pixmap_y2) * scale_y)
        
        # 确保框选区域有效
        if x2 <= x1 or y2 <= y1:
            self.status_bar.showMessage("无效的框选区域！")
            self.display_image(self.original_image)
            return
            
        self.selected_rect = (x1, y1, x2, y2)
        
        # 创建模板图像
        template = self.original_image[y1:y2, x1:x2]
        self.current_template = template
        
        # 在右上角显示模板预览
        self.show_template_preview(template)
        
        # 在原图上显示框选结果
        temp_image = self.original_image.copy()
        cv2.rectangle(temp_image, (x1, y1), (x2, y2), (0, 255, 0), 2)
        self.display_image(temp_image)
        
        self.status_bar.showMessage(f"已创建模板，大小: {template.shape[1]}x{template.shape[0]}")
    
    def show_template_preview(self, template):
        """在右上角显示模板预览"""
        if template is None:
            return
            
        # 将OpenCV图像转换为Qt图像
        height, width, channel = template.shape
        bytesPerLine = 3 * width
        qImg = QImage(template.data, width, height, bytesPerLine, QImage.Format_RGB888).rgbSwapped()
        
        # 缩放图像以适应预览窗口
        scaled_qImg = qImg.scaled(200, 200, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        
        self.template_preview.setPixmap(QPixmap.fromImage(scaled_qImg))
    
    def create_template_from_selection(self):
        """从框选创建模板"""
        if self.selected_rect is None:
            QMessageBox.warning(self, "警告", "请先在图片上框选模板区域！")
            return
            
        if self.current_template is None:
            QMessageBox.warning(self, "警告", "未创建任何模板！")
            return
            
        # 生成模板名称
        template_name = f"template_{len(self.templates) + 1}"
        
        # 添加到模板列表
        self.templates.append((template_name, self.current_template.copy()))
        
        # 更新列表显示
        self.template_list.addItem(template_name)
        
        self.status_bar.showMessage(f"已创建模板: {template_name}")
    
    def save_current_template(self):
        """保存当前模板"""
        if self.current_template is None:
            QMessageBox.warning(self, "警告", "未创建任何模板！")
            return
            
        file_path, _ = QFileDialog.getSaveFileName(self, "保存模板", ".", "图像文件 (*.jpg *.png *.bmp)")
        if file_path:
            cv2.imwrite(file_path, self.current_template)
            self.status_bar.showMessage(f"模板已保存到: {file_path}")
    
    def delete_selected_template(self):
        """删除选中的模板"""
        current_item = self.template_list.currentItem()
        if current_item:
            index = self.template_list.row(current_item)
            del self.templates[index]
            self.template_list.takeItem(index)
            self.status_bar.showMessage("已删除选中的模板")
            
            # 如果删除的是当前选中的模板，则清空预览
            if self.template_list.currentItem() is None:
                self.current_template = None
                self.show_template_preview(None)
        else:
            QMessageBox.warning(self, "警告", "请先选择一个模板！")
    
    def on_template_selected(self, item):
        """选中模板时更新预览"""
        index = self.template_list.row(item)
        if 0 <= index < len(self.templates):
            template_name, template_image = self.templates[index]
            self.current_template = template_image
            self.show_template_preview(template_image)
            self.status_bar.showMessage(f"已选中模板: {template_name}")
    
    def load_example(self):
        """加载示例图片"""
        try:
            # 加载少女塔示例
            map_path = os.path.join("examples", "maidens-tower", "istanbul-map.jpg")
            template_path = os.path.join("examples", "maidens-tower", "maidens-tower.jpg")
            
            if os.path.exists(map_path) and os.path.exists(template_path):
                self.original_image = cv2.imread(map_path)
                self.current_template = cv2.imread(template_path)
                
                # 显示地图图片
                self.display_image(self.original_image)
                
                # 在右上角显示模板预览
                self.show_template_preview(self.current_template)
                
                # 将模板添加到模板列表
                template_name = "少女塔示例模板"
                if template_name not in [t[0] for t in self.templates]:
                    self.templates.append((template_name, self.current_template.copy()))
                    self.template_list.addItem(template_name)
                    self.status_bar.showMessage("已加载少女塔示例图片")
                else:
                    self.status_bar.showMessage("示例模板已存在")
            else:
                self.status_bar.showMessage("示例图片不存在")
        except Exception as e:
            self.status_bar.showMessage(f"加载示例失败: {str(e)}")
    
    def start_matching(self):
        """开始模板匹配"""
        if self.original_image is None:
            QMessageBox.warning(self, "警告", "请先打开一张图片！")
            return
            
        if self.current_template is None:
            QMessageBox.warning(self, "警告", "请先创建或选择一个模板！")
            return
            
        try:
            self.status_bar.showMessage("正在执行模板匹配...")
            
            # 转换为灰度图像
            img_gray = cv2.cvtColor(self.original_image, cv2.COLOR_BGR2GRAY)
            template_gray = cv2.cvtColor(self.current_template, cv2.COLOR_BGR2GRAY)
            
            # 直方图均衡化
            img_eq = cv2.equalizeHist(img_gray)
            template_eq = cv2.equalizeHist(template_gray)
            
            # 初始化SIFT检测器
            sift = cv2.SIFT_create()
            
            # 查找关键点和描述符
            kp1, des1 = sift.detectAndCompute(template_eq, None)
            kp2, des2 = sift.detectAndCompute(img_eq, None)
            
            # 使用FLANN匹配器
            FLANN_INDEX_KDTREE = 0
            index_params = dict(algorithm=FLANN_INDEX_KDTREE, trees=5)
            search_params = dict(checks=50)
            
            flann = cv2.FlannBasedMatcher(index_params, search_params)
            matches = flann.knnMatch(des1, des2, k=2)
            
            # 应用Lowe's比率测试
            good = []
            for m, n in matches:
                if m.distance < 0.7 * n.distance:
                    good.append(m)
            
            if len(good) > MIN_MATCH_COUNT:
                src_pts = np.float32([kp1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
                dst_pts = np.float32([kp2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
                
                # 计算单应性矩阵
                M, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
                matchesMask = mask.ravel().tolist()
                
                h, w = template_eq.shape
                pts = np.float32([[0, 0], [0, h-1], [w-1, h-1], [w-1, 0]]).reshape(-1, 1, 2)
                dst = cv2.perspectiveTransform(pts, M)
                
                # 绘制匹配结果
                result_img = cv2.polylines(self.original_image.copy(), [np.int32(dst)], True, (0, 255, 0), 3, cv2.LINE_AA)
                
                # 显示结果
                self.display_image(result_img)
                
                # 计算中心点
                center_x = (dst[0][0][0] + dst[1][0][0] + dst[2][0][0] + dst[3][0][0]) / 4
                center_y = (dst[0][0][1] + dst[1][0][1] + dst[2][0][1] + dst[3][0][1]) / 4
                
                self.status_bar.showMessage(f"匹配成功！中心点坐标: ({center_x:.2f}, {center_y:.2f})")
                
            else:
                self.status_bar.showMessage(f"匹配失败！找到的匹配点不足: {len(good)}/{MIN_MATCH_COUNT}")
                QMessageBox.information(self, "匹配结果", f"匹配失败！找到的匹配点不足: {len(good)}/{MIN_MATCH_COUNT}")
                
        except Exception as e:
            self.status_bar.showMessage(f"匹配错误: {str(e)}")
            QMessageBox.critical(self, "错误", f"匹配过程中发生错误: {str(e)}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TemplateMatcherApp()
    window.show()
    sys.exit(app.exec_())