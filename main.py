from pathlib import Path
import random
import pygame

pygame.init()

game_mode = None
ai_difficulty = None # 'easy','medium','hard'

WIDTH = 640
HEIGHT = 640
ROWS = 8
COLS = 8
SQUARE_SIZE = WIDTH // COLS

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Chess")

font = pygame.font.SysFont(None, 36)
big_font = pygame.font.SysFont(None, 54)

LIGHT = (240, 217, 181)
DARK = (181, 136, 99)
YELLOW = (255, 255, 0)
GREEN = (0, 255, 0)
RED = (255, 0, 0)
BLUE = (80, 140, 255)

EMPTY = ""

board = [
    ["br", "bn", "bb", "bq", "bk", "bb", "bn", "br"],
    ["bp", "bp", "bp", "bp", "bp", "bp", "bp", "bp"],
    ["", "", "", "", "", "", "", ""],
    ["", "", "", "", "", "", "", ""],
    ["", "", "", "", "", "", "", ""],
    ["", "", "", "", "", "", "", ""],
    ["wp", "wp", "wp", "wp", "wp", "wp", "wp", "wp"],
    ["wr", "wn", "wb", "wq", "wk", "wb", "wn", "wr"],
]

white_to_move = True
game_mode = None  # "local" or "ai"

selected_piece = None
selected_pos = None
valid_moves = []
dragging = False

last_move = None
history = []

promotion_pending = None

castle_rights = {
    "w_kingside": True,
    "w_queenside": True,
    "b_kingside": True,
    "b_queenside": True,
}

en_passant_target = None

PIECE_VALUES = {
    "p": 1,
    "n": 3,
    "b": 3,
    "r": 5,
    "q": 9,
    "k": 100,
}


def load_images():
    images = {}
    base_path = Path(__file__).resolve().parent / "pieces"

    files = {
        "wp": "white-pawn.png",
        "wr": "white-rook.png",
        "wn": "white-knight.png",
        "wb": "white-bishop.png",
        "wq": "white-queen.png",
        "wk": "white-king.png",
        "bp": "black-pawn.png",
        "br": "black-rook.png",
        "bn": "black-knight.png",
        "bb": "black-bishop.png",
        "bq": "black-queen.png",
        "bk": "black-king.png",
    }

    for piece, filename in files.items():
        path = base_path / filename
        image = pygame.image.load(str(path))
        image = pygame.transform.scale(image, (SQUARE_SIZE, SQUARE_SIZE))
        images[piece] = image

    return images


piece_images = load_images()


def copy_board(b):
    return [row[:] for row in b]


def save_state():
    history.append({
        "board": copy_board(board),
        "white_to_move": white_to_move,
        "castle_rights": castle_rights.copy(),
        "en_passant_target": en_passant_target,
        "last_move": last_move,
    })


def restore_state(state):
    global board, white_to_move, castle_rights, en_passant_target, last_move
    board = copy_board(state["board"])
    white_to_move = state["white_to_move"]
    castle_rights = state["castle_rights"].copy()
    en_passant_target = state["en_passant_target"]
    last_move = state["last_move"]


def undo_move():
    if not history:
        return

    if game_mode == "ai" and len(history) >= 2 and white_to_move:
        restore_state(history.pop())
        restore_state(history.pop())
    else:
        restore_state(history.pop())


def in_bounds(row, col):
    return 0 <= row < 8 and 0 <= col < 8


def same_team(piece, other):
    return piece and other and piece[0] == other[0]


def enemy(piece, other):
    return piece and other and piece[0] != other[0]


def get_square_from_mouse(pos):
    x, y = pos
    return y // SQUARE_SIZE, x // SQUARE_SIZE


def find_king(b, color):
    target = color + "k"

    for r in range(8):
        for c in range(8):
            if b[r][c] == target:
                return r, c

    return None


def square_attacked(b, row, col, by_color):
    pawn_dir = -1 if by_color == "w" else 1

    for dc in [-1, 1]:
        r = row - pawn_dir
        c = col - dc

        if in_bounds(r, c) and b[r][c] == by_color + "p":
            return True

    for dr, dc in [
        (-2, -1), (-2, 1), (-1, -2), (-1, 2),
        (1, -2), (1, 2), (2, -1), (2, 1)
    ]:
        r = row + dr
        c = col + dc

        if in_bounds(r, c) and b[r][c] == by_color + "n":
            return True

    for dr, dc in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
        r = row + dr
        c = col + dc

        while in_bounds(r, c):
            piece = b[r][c]

            if piece:
                if piece[0] == by_color and piece[1] in ["b", "q"]:
                    return True
                break

            r += dr
            c += dc

    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        r = row + dr
        c = col + dc

        while in_bounds(r, c):
            piece = b[r][c]

            if piece:
                if piece[0] == by_color and piece[1] in ["r", "q"]:
                    return True
                break

            r += dr
            c += dc

    for dr in [-1, 0, 1]:
        for dc in [-1, 0, 1]:
            if dr == 0 and dc == 0:
                continue

            r = row + dr
            c = col + dc

            if in_bounds(r, c) and b[r][c] == by_color + "k":
                return True

    return False


def in_check(b, color):
    king = find_king(b, color)

    if king is None:
        return False

    enemy_color = "b" if color == "w" else "w"
    return square_attacked(b, king[0], king[1], enemy_color)


def get_piece_moves(b, row, col):
    piece = b[row][col]

    if piece == "":
        return []

    color = piece[0]
    kind = piece[1]
    moves = []

    if kind == "p":
        direction = -1 if color == "w" else 1
        start_row = 6 if color == "w" else 1

        if in_bounds(row + direction, col) and b[row + direction][col] == "":
            moves.append((row + direction, col))

            if row == start_row and b[row + 2 * direction][col] == "":
                moves.append((row + 2 * direction, col))

        for dc in [-1, 1]:
            r = row + direction
            c = col + dc

            if in_bounds(r, c):
                if enemy(piece, b[r][c]):
                    moves.append((r, c))

                if en_passant_target == (r, c):
                    moves.append((r, c))

    elif kind == "n":
        for dr, dc in [
            (-2, -1), (-2, 1), (-1, -2), (-1, 2),
            (1, -2), (1, 2), (2, -1), (2, 1)
        ]:
            r = row + dr
            c = col + dc

            if in_bounds(r, c) and not same_team(piece, b[r][c]):
                moves.append((r, c))

    elif kind in ["b", "r", "q"]:
        directions = []

        if kind in ["b", "q"]:
            directions += [(-1, -1), (-1, 1), (1, -1), (1, 1)]

        if kind in ["r", "q"]:
            directions += [(-1, 0), (1, 0), (0, -1), (0, 1)]

        for dr, dc in directions:
            r = row + dr
            c = col + dc

            while in_bounds(r, c):
                if b[r][c] == "":
                    moves.append((r, c))
                else:
                    if enemy(piece, b[r][c]):
                        moves.append((r, c))
                    break

                r += dr
                c += dc

    elif kind == "k":
        for dr in [-1, 0, 1]:
            for dc in [-1, 0, 1]:
                if dr == 0 and dc == 0:
                    continue

                r = row + dr
                c = col + dc

                if in_bounds(r, c) and not same_team(piece, b[r][c]):
                    moves.append((r, c))

        enemy_color = "b" if color == "w" else "w"

        if color == "w" and row == 7 and col == 4 and not in_check(b, "w"):
            if castle_rights["w_kingside"] and b[7][5] == "" and b[7][6] == "":
                if not square_attacked(b, 7, 5, enemy_color) and not square_attacked(b, 7, 6, enemy_color):
                    moves.append((7, 6))

            if castle_rights["w_queenside"] and b[7][1] == "" and b[7][2] == "" and b[7][3] == "":
                if not square_attacked(b, 7, 3, enemy_color) and not square_attacked(b, 7, 2, enemy_color):
                    moves.append((7, 2))

        if color == "b" and row == 0 and col == 4 and not in_check(b, "b"):
            if castle_rights["b_kingside"] and b[0][5] == "" and b[0][6] == "":
                if not square_attacked(b, 0, 5, enemy_color) and not square_attacked(b, 0, 6, enemy_color):
                    moves.append((0, 6))

            if castle_rights["b_queenside"] and b[0][1] == "" and b[0][2] == "" and b[0][3] == "":
                if not square_attacked(b, 0, 3, enemy_color) and not square_attacked(b, 0, 2, enemy_color):
                    moves.append((0, 2))

    return moves


def make_temp_move(b, start, end):
    temp = copy_board(b)

    sr, sc = start
    er, ec = end
    piece = temp[sr][sc]

    if piece[1] == "p" and end == en_passant_target and temp[er][ec] == "":
        temp[sr][ec] = ""

    temp[er][ec] = piece
    temp[sr][sc] = ""

    if piece[1] == "k" and abs(ec - sc) == 2:
        if ec == 6:
            temp[er][5] = temp[er][7]
            temp[er][7] = ""
        elif ec == 2:
            temp[er][3] = temp[er][0]
            temp[er][0] = ""

    return temp


def get_legal_moves(b, row, col):
    piece = b[row][col]

    if piece == "":
        return []

    color = piece[0]
    legal = []

    for move in get_piece_moves(b, row, col):
        temp = make_temp_move(b, (row, col), move)

        if not in_check(temp, color):
            legal.append(move)

    return legal


def is_promotion(start, end):
    sr, sc = start
    er, ec = end

    piece = board[sr][sc]

    return piece[1] == "p" and ((piece[0] == "w" and er == 0) or (piece[0] == "b" and er == 7))


def move_piece(start, end, promotion_choice="q"):
    global white_to_move, en_passant_target, last_move

    save_state()

    sr, sc = start
    er, ec = end

    piece = board[sr][sc]
    captured_piece = board[er][ec]

    old_en_passant = en_passant_target
    en_passant_target = None

    if piece[1] == "p" and end == old_en_passant and captured_piece == "":
        board[sr][ec] = ""

    board[er][ec] = piece
    board[sr][sc] = ""

    if piece[1] == "p":
        if piece[0] == "w" and er == 0:
            board[er][ec] = "w" + promotion_choice
        elif piece[0] == "b" and er == 7:
            board[er][ec] = "b" + promotion_choice

    if piece[1] == "p" and abs(er - sr) == 2:
        en_passant_target = ((sr + er) // 2, sc)

    if piece[1] == "k" and abs(ec - sc) == 2:
        if ec == 6:
            board[er][5] = board[er][7]
            board[er][7] = ""
        elif ec == 2:
            board[er][3] = board[er][0]
            board[er][0] = ""

    update_castle_rights(piece, captured_piece, start, end)

    last_move = (start, end)
    white_to_move = not white_to_move


def update_castle_rights(piece, captured_piece, start, end):
    if piece == "wk":
        castle_rights["w_kingside"] = False
        castle_rights["w_queenside"] = False

    if piece == "bk":
        castle_rights["b_kingside"] = False
        castle_rights["b_queenside"] = False

    if piece == "wr":
        if start == (7, 0):
            castle_rights["w_queenside"] = False
        elif start == (7, 7):
            castle_rights["w_kingside"] = False

    if piece == "br":
        if start == (0, 0):
            castle_rights["b_queenside"] = False
        elif start == (0, 7):
            castle_rights["b_kingside"] = False

    if captured_piece == "wr":
        if end == (7, 0):
            castle_rights["w_queenside"] = False
        elif end == (7, 7):
            castle_rights["w_kingside"] = False

    if captured_piece == "br":
        if end == (0, 0):
            castle_rights["b_queenside"] = False
        elif end == (0, 7):
            castle_rights["b_kingside"] = False


def get_all_legal_moves(color):
    all_moves = []

    for r in range(8):
        for c in range(8):
            piece = board[r][c]

            if piece != "" and piece[0] == color:
                moves = get_legal_moves(board, r, c)

                for move in moves:
                    all_moves.append(((r, c), move))

    return all_moves


def evaluate_board():
    score = 0

    for row in board:
        for piece in row:
            if piece:
                value = PIECE_VALUES[piece[1]]

                if piece[0] == "b":
                    score += value
                else:
                    score -= value

    return score


def minimax(depth, maximizing):
    color = "b" if maximizing else "w"
    moves = get_all_legal_moves(color)

    if depth == 0 or not moves:
        return evaluate_board(), None

    best_move = None

    if maximizing:
        best_score = -9999

        for start, end in moves:
            state = {
                "board": copy_board(board),
                "white_to_move": white_to_move,
                "castle_rights": castle_rights.copy(),
                "en_passant_target": en_passant_target,
                "last_move": last_move,
            }

            move_piece(start, end, "q")
            score, move = minimax(depth - 1, False)
            restore_state(state)

            if score > best_score:
                best_score = score
                best_move = (start, end)

        return best_score, best_move

    else:
        best_score = 9999

        for start, end in moves:
            state = {
                "board": copy_board(board),
                "white_to_move": white_to_move,
                "castle_rights": castle_rights.copy(),
                "en_passant_target": en_passant_target,
                "last_move": last_move,
            }

            move_piece(start, end, "q")
            score, move = minimax(depth - 1, True)
            restore_state(state)

            if score < best_score:
                best_score = score
                best_move = (start, end)

        return best_score, best_move


def ai_move():
    moves = get_all_legal_moves("b")

    if not moves:
        return

    if ai_difficulty == "easy":
        start, end = random.choice(moves)

    elif ai_difficulty == "medium":
        best_score = -9999
        best_moves = []

        for start, end in moves:
            er, ec = end
            target = board[er][ec]
            score = random.random()

            if target:
                score += PIECE_VALUES[target[1]] * 10

            if is_promotion(start, end):
                score += 90

            if score > best_score:
                best_score = score
                best_moves = [(start, end)]
            elif score == best_score:
                best_moves.append((start, end))

        start, end = random.choice(best_moves)

    else:
        score, move = minimax(3, True)

        if move is None:
            start, end = random.choice(moves)
        else:
            start, end = move

    move_piece(start, end, "q")

def has_legal_moves(color):
    return len(get_all_legal_moves(color)) > 0


def get_game_status():
    color = "w" if white_to_move else "b"

    if not has_legal_moves(color):
        if in_check(board, color):
            return "Checkmate!"
        else:
            return "Stalemate!"

    if in_check(board, color):
        return "Check!"

    return ""


def draw_board():
    for row in range(ROWS):
        for col in range(COLS):
            color = LIGHT if (row + col) % 2 == 0 else DARK
            pygame.draw.rect(screen, color, (col * SQUARE_SIZE, row * SQUARE_SIZE, SQUARE_SIZE, SQUARE_SIZE))


def draw_transparent_square(row, col, color, alpha):
    surface = pygame.Surface((SQUARE_SIZE, SQUARE_SIZE))
    surface.set_alpha(alpha)
    surface.fill(color)
    screen.blit(surface, (col * SQUARE_SIZE, row * SQUARE_SIZE))


def draw_highlights():
    if last_move:
        start, end = last_move
        draw_transparent_square(start[0], start[1], BLUE, 100)
        draw_transparent_square(end[0], end[1], BLUE, 100)

    if selected_pos:
        draw_transparent_square(selected_pos[0], selected_pos[1], YELLOW, 120)

    for move in valid_moves:
        draw_transparent_square(move[0], move[1], GREEN, 100)

    for color in ["w", "b"]:
        if in_check(board, color):
            king = find_king(board, color)

            if king:
                draw_transparent_square(king[0], king[1], RED, 120)


def draw_pieces():
    for row in range(ROWS):
        for col in range(COLS):
            if dragging and selected_pos == (row, col):
                continue

            piece = board[row][col]

            if piece:
                screen.blit(piece_images[piece], (col * SQUARE_SIZE, row * SQUARE_SIZE))

    if dragging and selected_piece:
        x, y = pygame.mouse.get_pos()
        screen.blit(piece_images[selected_piece], (x - SQUARE_SIZE // 2, y - SQUARE_SIZE // 2))


def draw_text():
    turn = "White to move" if white_to_move else "Black to move"
    status = get_game_status()

    text = font.render(turn, True, (0, 0, 0))
    screen.blit(text, (10, 10))

    if status:
        status_text = font.render(status, True, (180, 0, 0))
        screen.blit(status_text, (10, 45))


def draw_menu():
    screen.fill((40, 40, 40))

    title = big_font.render("Chess", True, (255, 255, 255))
    local = font.render("1 - Local Multiplayer", True, (255, 255, 255))
    easy = font.render("2 - AI Easy", True, (255, 255, 255))
    medium = font.render("3 - AI Medium", True, (255, 255, 255))
    hard = font.render("4 - AI Hard", True, (255, 255, 255))

    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 150))
    screen.blit(local, (WIDTH // 2 - local.get_width() // 2, 250))
    screen.blit(easy, (WIDTH // 2 - easy.get_width() // 2, 300))
    screen.blit(medium, (WIDTH // 2 - medium.get_width() // 2, 350))
    screen.blit(hard, (WIDTH // 2 - hard.get_width() // 2, 400))

def draw_promotion_menu():
    overlay = pygame.Surface((WIDTH, HEIGHT))
    overlay.set_alpha(180)
    overlay.fill((0, 0, 0))
    screen.blit(overlay, (0, 0))

    options = ["q", "r", "b", "n"]
    color = board[promotion_pending[0][0]][promotion_pending[0][1]][0]

    box_width = 80
    start_x = WIDTH // 2 - 160
    y = HEIGHT // 2 - 40

    for i, piece_type in enumerate(options):
        x = start_x + i * box_width
        pygame.draw.rect(screen, (230, 230, 230), (x, y, box_width, box_width))
        piece = color + piece_type
        screen.blit(piece_images[piece], (x, y))


def get_promotion_choice(pos):
    x, y = pos

    box_width = 80
    start_x = WIDTH // 2 - 160
    box_y = HEIGHT // 2 - 40

    if not (box_y <= y <= box_y + box_width):
        return None

    options = ["q", "r", "b", "n"]

    for i, choice in enumerate(options):
        box_x = start_x + i * box_width

        if box_x <= x <= box_x + box_width:
            return choice

    return None


running = True

while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        if game_mode is None:
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    game_mode = "local"
                elif event.key == pygame.K_2:
                    game_mode = "ai"
                    ai_difficulty = 'easy'
                elif event.key == pygame.K_3:
                    game_mode = "ai"
                    ai_difficulty = 'medium'
                elif event.key == pygame.K_4:
                    game_mode = "ai"
                    ai_difficulty = 'hard'

            continue

        if promotion_pending:
            if event.type == pygame.MOUSEBUTTONDOWN:
                choice = get_promotion_choice(pygame.mouse.get_pos())

                if choice:
                    start, end = promotion_pending
                    promotion_pending = None
                    move_piece(start, end, choice)

                    if game_mode == "ai" and not white_to_move:
                        ai_move()

            continue

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_u:
                undo_move()

        if game_mode == "ai" and not white_to_move:
            continue

        if event.type == pygame.MOUSEBUTTONDOWN:
            row, col = get_square_from_mouse(pygame.mouse.get_pos())

            if in_bounds(row, col):
                piece = board[row][col]

                if piece:
                    if white_to_move and piece[0] != "w":
                        continue

                    if not white_to_move and piece[0] != "b":
                        continue

                    selected_piece = piece
                    selected_pos = (row, col)
                    valid_moves = get_legal_moves(board, row, col)
                    dragging = True

        if event.type == pygame.MOUSEBUTTONUP:
            if dragging and selected_pos:
                row, col = get_square_from_mouse(pygame.mouse.get_pos())

                if in_bounds(row, col) and (row, col) in valid_moves:
                    if is_promotion(selected_pos, (row, col)):
                        promotion_pending = (selected_pos, (row, col))
                    else:
                        move_piece(selected_pos, (row, col))

                        if game_mode == "ai" and not white_to_move:
                            ai_move()

                selected_piece = None
                selected_pos = None
                valid_moves = []
                dragging = False

    if game_mode is None:
        draw_menu()
    else:
        draw_board()
        draw_highlights()
        draw_pieces()
        draw_text()

        if promotion_pending:
            draw_promotion_menu()

    pygame.display.update()

pygame.quit()