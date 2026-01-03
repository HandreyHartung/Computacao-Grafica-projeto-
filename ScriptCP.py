import sys
import os
import math
import random
from PIL import Image  # NOVO: Necessário para carregar texturas PNG

# Tente importar GLFW. Se não tiver, avisa o usuário.
try:
    import glfw
    from OpenGL.GL import *
    from OpenGL.GLU import *
except ImportError:
    print("ERRO: As bibliotecas 'glfw' e 'PyOpenGL' são necessárias.")
    print("Por favor, instale com: pip install glfw PyOpenGL")
    sys.exit(1)


# --- CONFIGURAÇÕES DE ARQUIVO ---
MODEL_FILENAME = 'TestRBHonda.obj'
TEXTURE_FILENAME = 'car_skin.png'  # <--- SUA IMAGEM DEVE TER ESSE NOME

# --- CORES ---
COLOR_BODY = (1.0, 1.0, 1.0)  # Branco (Base para a lataria)
COLOR_FLOOR_DARK = (0.1, 0.1, 0.1)  # Assoalho escuro
COLOR_DETAILS = (0.08, 0.08, 0.08)  # Detalhes (Carbono)
COLOR_HIGHLIGHT = (1.0, 0.0, 1.0)  # Raio-X (Rosa)


def load_texture(filename):
    """Carrega a imagem PNG com Pillow (PIL) e a envia ao OpenGL."""
    try:
        # 1. Abre a imagem usando Pillow
        img = Image.open(filename)

        # 2. Transpõe a imagem (OpenGL espera a origem em baixo, Pillow em cima)
        img = img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)

        # 3. Converte para formato RGBA (necessário para transparência e cores)
        img_data = img.convert("RGBA").tobytes()
        width, height = img.size

        # 4. Gera uma ID de textura para o OpenGL
        texture_id = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, texture_id)

        # 5. Configura a filtragem e repetição
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)

        # 6. Envia os dados da imagem para o OpenGL
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, width, height,
                     0, GL_RGBA, GL_UNSIGNED_BYTE, img_data)

        print(
            f"SUCESSO: Textura '{filename}' carregada ({width}x{height} com canal ALPHA)!")
        return texture_id

    except FileNotFoundError:
        print(
            f"ERRO: Arquivo de textura '{filename}' não encontrado. O carro ficará branco.")
        return None
    except Exception as e:
        print(f"ERRO ao carregar a textura: {e}. O carro ficará branco.")
        return None


# --- CLASSE CustomOBJLoader (Mantida) ---
class CustomOBJLoader:
    def __init__(self, filename):
        self.vertices = []
        self.normals = []
        self.tex_coords = []
        self.parts = {}
        self.part_names_list = []

        print(f"Lendo modelo 3D: {filename}...")
        try:
            with open(filename, 'r') as f:
                current_part = "Default"
                self.parts[current_part] = []
                for line in f:
                    if line.startswith('#'):
                        continue
                    values = line.split()
                    if not values:
                        continue

                    if values[0] == 'v':
                        self.vertices.append(list(map(float, values[1:4])))
                    elif values[0] == 'vn':
                        self.normals.append(list(map(float, values[1:4])))
                    elif values[0] == 'vt':
                        self.tex_coords.append(list(map(float, values[1:3])))
                    elif values[0] == 'g' or values[0] == 'o':
                        current_part = values[1] if len(
                            values) > 1 else f"Mesh.{len(self.parts)}"
                        if current_part not in self.parts:
                            self.parts[current_part] = []
                            self.part_names_list.append(current_part)
                    elif values[0] == 'f':
                        face = []
                        for v in values[1:]:
                            w = v.split('/')
                            v_idx = int(w[0])-1
                            vt_idx = int(w[1])-1 if len(w) > 1 and w[1] else -1
                            n_idx = int(w[2])-1 if len(w) > 2 and w[2] else -1
                            face.append((v_idx, vt_idx, n_idx))
                        self.parts[current_part].append(face)
            print(f"Modelo carregado. Partes encontradas: {len(self.parts)}")
        except FileNotFoundError:
            print("ERRO CRÍTICO: Arquivo .obj não encontrado!")
            sys.exit()


# --- CLASSE F1Environment (Corrigida) ---
class F1Environment:
    def __init__(self):
        # Configurações do ambiente (não dependem do contexto OpenGL)
        self.track_radius = 70.0
        self.car_angle = 0.0
        self.speed = 0.0
        self.cam_dist = 18.0
        self.cam_height = 6.0
        self.cam_rot_offset = 0.0
        self.debug_mode = False
        self.selected_part_index = -1
        self.window_width = 1280
        self.window_height = 720

        self.model = CustomOBJLoader(MODEL_FILENAME)

        # Inicializa variáveis que serão preenchidas em setup_opengl
        self.car_texture_id = None
        self.tree_list = None

    def setup_opengl(self):
        # Funções que DEVEM ser chamadas após a criação do contexto GLFW

        self.car_texture_id = load_texture(TEXTURE_FILENAME)
        self.setup_lighting()

        # Cria a Display List da árvore
        self.tree_list = glGenLists(1)
        glNewList(self.tree_list, GL_COMPILE)
        self.build_tree()
        glEndList()

    def setup_lighting(self):
        # GL_LIGHTING e GL_COLOR_MATERIAL só funcionam no perfil de Compatibilidade
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_LIGHTING)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glEnable(GL_LIGHT0)
        glEnable(GL_NORMALIZE)
        glEnable(GL_COLOR_MATERIAL)
        glLightfv(GL_LIGHT0, GL_POSITION, [0.0, 100.0, 0.0, 1.0])
        glLightfv(GL_LIGHT0, GL_DIFFUSE, [1.0, 1.0, 0.95, 1.0])
        glLightModelfv(GL_LIGHT_MODEL_AMBIENT, [
            0.6, 0.6, 0.6, 1.0])  # Luz ambiente forte
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)

    def build_tree(self):
        glColor3f(0.4, 0.25, 0.1)
        glPushMatrix()
        glRotatef(-90, 1, 0, 0)
        gluCylinder(gluNewQuadric(), 0.6, 0.6, 4.0, 6, 1)
        glPopMatrix()
        glColor3f(0.1, 0.35, 0.1)
        glPushMatrix()
        glTranslatef(0, 3.0, 0)
        glRotatef(-90, 1, 0, 0)
        gluCylinder(gluNewQuadric(), 2.5, 0.0, 5.0, 8, 1)
        glTranslatef(0, 0, 2.0)
        gluCylinder(gluNewQuadric(), 2.0, 0.0, 4.0, 8, 1)
        glPopMatrix()

    def draw_forest(self):
        if not self.tree_list:
            return

        random.seed(42)
        for i in range(150):
            angle = random.uniform(0, 360)
            radius_offset = random.uniform(15, 50)
            radius = self.track_radius + \
                radius_offset if random.random() > 0.3 else self.track_radius - radius_offset - 10
            x = math.sin(math.radians(angle)) * radius
            z = math.cos(math.radians(angle)) * radius
            glPushMatrix()
            glTranslatef(x, -0.38, z)
            s = random.uniform(0.8, 1.5)
            glScalef(s, s, s)
            glCallList(self.tree_list)
            glPopMatrix()

    def draw_track(self):
        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)
        segments = 180
        width = 12.0
        y = -0.38

        for i in range(segments):
            a1 = math.radians(i * 2)
            a2 = math.radians((i + 1) * 2)
            sin1, cos1 = math.sin(a1), math.cos(a1)
            sin2, cos2 = math.sin(a2), math.cos(a2)

            # Asfalto
            glColor3f(0.15, 0.15, 0.18)
            glBegin(GL_QUADS)
            glVertex3f(sin1*(self.track_radius-width),
                       y, cos1*(self.track_radius-width))
            glVertex3f(sin1*(self.track_radius+width),
                       y, cos1*(self.track_radius+width))
            glVertex3f(sin2*(self.track_radius+width),
                       y, cos2*(self.track_radius+width))
            glVertex3f(sin2*(self.track_radius-width),
                       y, cos2*(self.track_radius-width))
            glEnd()

            # Zebras
            if i % 4 < 2:
                glColor3f(0.9, 0.9, 0.9)
            else:
                glColor3f(0.8, 0.1, 0.1)

            zw = 1.5
            glBegin(GL_QUADS)
            glVertex3f(sin1*(self.track_radius+width), y +
                       0.05, cos1*(self.track_radius+width))
            glVertex3f(sin1*(self.track_radius+width+zw), y +
                       0.05, cos1*(self.track_radius+width+zw))
            glVertex3f(sin2*(self.track_radius+width+zw), y +
                       0.05, cos2*(self.track_radius+width+zw))
            glVertex3f(sin2*(self.track_radius+width), y +
                       0.05, cos2*(self.track_radius+width))
            glEnd()
            glBegin(GL_QUADS)
            glVertex3f(sin1*(self.track_radius-width), y +
                       0.05, cos1*(self.track_radius-width))
            glVertex3f(sin1*(self.track_radius-width-zw), y +
                       0.05, cos1*(self.track_radius-width-zw))
            glVertex3f(sin2*(self.track_radius-width-zw), y +
                       0.05, cos2*(self.track_radius-width-zw))
            glVertex3f(sin2*(self.track_radius-width), y +
                       0.05, cos2*(self.track_radius-width))
            glEnd()

        # Grama
        glColor3f(0.05, 0.2, 0.05)
        glBegin(GL_QUADS)
        S = 500
        glVertex3f(-S, y-0.1, -S)
        glVertex3f(S, y-0.1, -S)
        glVertex3f(S, y-0.1, S)
        glVertex3f(-S, y-0.1, S)
        glEnd()
        glEnable(GL_LIGHTING)

    def draw_car(self):
        for i, part_name in enumerate(self.model.part_names_list):
            faces = self.model.parts[part_name]

            # --- LÓGICA DE TEXTURA E COR ---
            use_texture_now = False

            if self.debug_mode and i == self.selected_part_index:
                glDisable(GL_TEXTURE_2D)
                glColor3fv(COLOR_HIGHLIGHT)

            elif part_name == "Body_Body_0":
                if self.car_texture_id is not None:
                    glEnable(GL_TEXTURE_2D)
                    glBindTexture(GL_TEXTURE_2D, self.car_texture_id)
                    glColor3f(1.0, 1.0, 1.0)
                    use_texture_now = True
                else:
                    glDisable(GL_TEXTURE_2D)
                    glColor3f(1.0, 1.0, 1.0)  # Cor de fallback

            elif part_name == "Bottom_Dark":
                glDisable(GL_TEXTURE_2D)
                glColor3fv(COLOR_FLOOR_DARK)
            else:
                glDisable(GL_TEXTURE_2D)
                glColor3fv(COLOR_DETAILS)

            # --- DESENHA A MALHA ---
            glBegin(GL_TRIANGLES)
            for face in faces:
                tri_indices = [[0, 1, 2], [0, 2, 3]] if len(face) > 3 else [
                    [0, 1, 2]]
                for tri in tri_indices:
                    for idx in tri:
                        if idx < len(face):
                            v_idx, vt_idx, n_idx = face[idx]

                            if use_texture_now and vt_idx >= 0:
                                glTexCoord2fv(self.model.tex_coords[vt_idx])

                            if n_idx >= 0:
                                glNormal3fv(self.model.normals[n_idx])
                            glVertex3fv(self.model.vertices[v_idx])
            glEnd()

            glDisable(GL_TEXTURE_2D)

    def render(self):
        self.car_angle += self.speed
        rad = math.radians(self.car_angle)
        car_x = math.sin(rad) * self.track_radius
        car_z = math.cos(rad) * self.track_radius

        glClearColor(0.53, 0.81, 0.92, 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glLoadIdentity()

        # Ajuste de Projeção (necessário aqui em GLFW, pois o Pygame fazia isso)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        aspect = self.window_width / self.window_height
        gluPerspective(45, aspect, 0.1, 1000.0)
        glMatrixMode(GL_MODELVIEW)

        cam_ang = math.radians(self.car_angle - 180 + self.cam_rot_offset)
        cam_x = car_x + math.sin(cam_ang) * self.cam_dist
        cam_z = car_z + math.cos(cam_ang) * self.cam_dist
        gluLookAt(cam_x, self.cam_height, cam_z,
                  car_x, -0.38+1.5, car_z, 0, 1, 0)

        self.draw_track()
        self.draw_forest()

        glPushMatrix()
        glTranslatef(car_x, -0.38, car_z)
        glRotatef(self.car_angle - 90, 0, 1, 0)
        self.draw_car()
        glPopMatrix()


def key_callback(window, key, scancode, action, mods):
    """Callback para capturar eventos de teclado em GLFW."""
    env = glfw.get_window_user_pointer(window)
    if key == glfw.KEY_ESCAPE and action == glfw.PRESS:
        glfw.set_window_should_close(window, True)

    if action == glfw.PRESS:
        if key == glfw.KEY_TAB:
            env.debug_mode = not env.debug_mode
            if env.debug_mode:
                env.selected_part_index = (
                    env.selected_part_index + 1) % len(env.model.part_names_list)
                print(
                    f"PEÇA: {env.model.part_names_list[env.selected_part_index]}")
        elif key == glfw.KEY_SPACE and env.debug_mode:
            env.selected_part_index = (
                env.selected_part_index + 1) % len(env.model.part_names_list)
            print(
                f"PEÇA: {env.model.part_names_list[env.selected_part_index]}")


# Variável global para armazenar o estado do mouse (não ideal, mas funciona para este exemplo)
last_x, last_y = 0, 0
first_mouse = True


def mouse_callback(window, xpos, ypos):
    """Callback para capturar movimento do mouse em GLFW."""
    global last_x, last_y, first_mouse
    env = glfw.get_window_user_pointer(window)

    if glfw.get_mouse_button(window, glfw.MOUSE_BUTTON_LEFT) == glfw.PRESS:
        if first_mouse:
            last_x = xpos
            last_y = ypos
            first_mouse = False

        xoffset = xpos - last_x
        # yoffset = last_y - ypos  # Não usamos Y para rotação na horizontal
        last_x = xpos
        last_y = ypos

        # Rotação da câmera (Substitui o evento MOUSEMOTION do Pygame)
        env.cam_rot_offset += xoffset * 0.5


def scroll_callback(window, xoffset, yoffset):
    """Callback para o scroll do mouse (zoom)."""
    env = glfw.get_window_user_pointer(window)
    if yoffset > 0:
        # Zoom In
        env.cam_dist = max(env.cam_dist - 2, 5.0)
    elif yoffset < 0:
        # Zoom Out
        env.cam_dist = min(env.cam_dist + 2, 50.0)


def main():
    if not glfw.init():
        sys.exit()

    width, height = 1280, 720
    title = "F1 - GLFW/OpenGL"

    # --- CONFIGURAÇÃO CORRIGIDA DE PERFIL OPENGL ---
    # O código utiliza funções Legacy (GL_LIGHTING, glGenLists).
    # O perfil de Compatibilidade é necessário para que essas funções funcionem.
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_COMPAT_PROFILE)
    # -----------------------------------------------

    # Multisample/Antialiasing
    glfw.window_hint(glfw.SAMPLES, 8)

    window = glfw.create_window(width, height, title, None, None)
    if not window:
        glfw.terminate()
        sys.exit()

    # O Contexto OpenGL PRECISA ser tornado atual antes de chamar qualquer função OpenGL!
    glfw.make_context_current(window)

    env = F1Environment()
    env.window_width = width
    env.window_height = height
    glfw.set_window_user_pointer(window, env)

    # Configuração do OpenGL após o contexto ser criado (carregamento de textura e listas)
    env.setup_opengl()

    # Configura os Callbacks
    glfw.set_key_callback(window, key_callback)
    glfw.set_cursor_pos_callback(window, mouse_callback)
    glfw.set_scroll_callback(window, scroll_callback)

    # Loop principal
    last_time = glfw.get_time()

    while not glfw.window_should_close(window):
        current_time = glfw.get_time()
        last_time = current_time

        # --- LÓGICA DE MOVIMENTO E ATRITO (W/S) ---
        accel_rate = 0.05

        if glfw.get_key(window, glfw.KEY_W) == glfw.PRESS:
            env.speed += accel_rate
        if glfw.get_key(window, glfw.KEY_S) == glfw.PRESS:
            env.speed -= accel_rate

        env.speed *= 0.985
        env.speed = max(min(env.speed, 1.5), -1.0)
        # --- FIM DA LÓGICA DE MOVIMENTO ---

        env.render()

        glfw.swap_buffers(window)
        glfw.poll_events()

    glfw.terminate()
    sys.exit()


if __name__ == "__main__":
    main()
