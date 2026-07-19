import curses
import random


class Singleton(type):
    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super(Singleton, cls).__call__(*args, **kwargs)
        return cls._instances[cls]


class Card:
    SUITS = ['♠', '♦', '♣', '♥']
    FACES = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
    FACE_VALUES = {'J': 10, 'Q': 10, 'K': 10, 'A': 1}

    def __init__(self, face: str, suit: str):
        self.face = face
        self.suit = suit
        self.value = Card.FACE_VALUES.get(face, None) or int(face)

    def __str__(self):
        return f"{self.face}{self.suit}"


class Deck:
    def __init__(self):
        self.cards = [Card(face, suit) for suit in Card.SUITS for face in Card.FACES]

    def shuffle(self):
        random.shuffle(self.cards)

    def __str__(self):
        return " ".join(str(card) for card in self.cards)


class Shoe:
    def __init__(self, num_decks: int):
        if num_decks <= 0:
            raise ValueError('num_decks must be positive')
        self.cards = []
        self.running_count = 0
        self.visible_count = 0
        for _ in range(num_decks):
            self.cards.extend(Deck().cards)
        self.total_cards = len(self.cards)
        random.shuffle(self.cards)

    @staticmethod
    def count_value(card):
        if (card.value >= 10 or card.face == 'A'):
            return -1
        elif (card.value <= 6 and card.face != 'A'):
            return 1
        return 0

    def draw_card(self):
        if not self.cards:
            raise IndexError('Shoe is empty')
        card = self.cards.pop()
        self.running_count += Shoe.count_value(card)
        return card

    def reveal_card(self, card):
        self.visible_count += Shoe.count_value(card)

    def remaining_fraction(self):
        if not self.total_cards:
            return 0.0
        return len(self.cards) / self.total_cards

    def __str__(self):
        return " ".join(str(card) for card in self.cards)


class Hand:
    def __init__(self):
        self.cards = []
        self.has_aces = False
        self.is_soft = False
        self.value = 0
        self.bet_amt = 0
        self.is_split_hand = False
        self.is_split_aces = False

    def __str__(self):
        return ", ".join(str(card) for card in self.cards)

    def _calculate_value(self):
        value = sum(card.value for card in self.cards)
        if self.has_aces and value + 10 <= 21:
            self.is_soft = True
            return value + 10
        self.is_soft = False
        return value

    def get_value_as_str(self):
        if self.is_soft:
            return f"{self.value - 10} ({self.value})"
        return f"{self.value}"

    def add_card(self, card):
        if card.face == 'A':
            self.has_aces = True
        self.cards.append(card)
        self.value = self._calculate_value()

    def is_blackjack(self):
        # A "natural" blackjack only counts on the original two-card hand,
        # not on a hand created by splitting.
        return len(self.cards) == 2 and self.value == 21 and not self.is_split_hand

    def is_busted(self):
        return self.value > 21

    def can_split(self):
        return len(self.cards) == 2 and self.cards[0].value == self.cards[1].value

    def bet(self, amount):
        self.bet_amt += amount


class Player:
    def __init__(self):
        self.hands = []
        self.bankroll = 0

    def bet(self, hand_index, amount):
        self.hands[hand_index].bet(amount)
        self.bankroll -= amount

    def hit(self, hand_index, card):
        self.hands[hand_index].add_card(card)

    def double(self, hand_index, card):
        self.bet(hand_index, self.hands[hand_index].bet_amt)
        self.hit(hand_index, card)

    def split(self, hand_index, shoe):
        hand = self.hands[hand_index]
        if not hand.can_split():
            raise ValueError('Hand cannot be split')
        if self.bankroll < hand.bet_amt:
            raise ValueError('Insufficient bankroll to split')

        card1, card2 = hand.cards
        is_aces = card1.face == 'A'

        hand1 = Hand()
        hand1.bet_amt = hand.bet_amt
        hand1.is_split_hand = True
        hand1.is_split_aces = is_aces
        hand1.add_card(card1)

        hand2 = Hand()
        hand2.bet_amt = hand.bet_amt
        hand2.is_split_hand = True
        hand2.is_split_aces = is_aces
        hand2.add_card(card2)

        self.bankroll -= hand.bet_amt  # matching bet on the new hand

        self.hands[hand_index:hand_index + 1] = [hand1, hand2]

        hand1.add_card(shoe.draw_card())
        hand2.add_card(shoe.draw_card())

    def win(self, amount):
        self.bankroll += amount


class Dealer(Player, metaclass=Singleton):
    def deal_card(self, shoe, hole_card=False):
        card = shoe.draw_card()
        if not hole_card:
            shoe.reveal_card(card)
        return card

    def deal_hand(self, shoe, hole_card=False):
        hand = Hand()
        hand.add_card(self.deal_card(shoe, hole_card))
        hand.add_card(self.deal_card(shoe))
        return hand


MAX_HANDS = 4  # original hand + up to 3 splits

CARD_WIDTH = 7
CARD_HEIGHT = 5
HAND_BLOCK_HEIGHT = CARD_HEIGHT + 1  # one label line + the card art
PROGRESS_BAR_WIDTH = 20


def card_lines(card):
    return [
        "┌─────┐",
        f"│{card.face.ljust(5)}│",
        f"│{card.suit.center(5)}│",
        f"│{card.face.rjust(5)}│",
        "└─────┘",
    ]


def card_sliver_lines(card):
    """A narrow 'peek' of a card (just its left edge) used to overlap cards
    in hands longer than 2, e.g.:
        ┌──┌─────┐
        │A │Q    │
        │♠ │  ♠  │
        │  │    Q│
        └──└─────┘
    """
    width = 2
    face = card.face.ljust(width)[:width]
    suit = card.suit.ljust(width)[:width]
    return [
        "┌" + "─" * width,
        f"│{face}",
        f"│{suit}",
        f"│{' ' * width}",
        "└" + "─" * width,
    ]


def card_back_lines():
    return [
        "┌─────┐",
        "│░░░░░│",
        "│░░░░░│",
        "│░░░░░│",
        "└─────┘",
    ]


def combine_cards(line_sets, gap=" "):
    if not line_sets:
        return [""] * CARD_HEIGHT
    return [gap.join(ls[row] for ls in line_sets) for row in range(CARD_HEIGHT)]


def render_hand_art(cards):
    """Full cards side by side for 2 or fewer; cards beyond the last overlap
    (shown as slivers) once a hand has more than 2 cards."""
    if not cards:
        return [""] * CARD_HEIGHT
    if len(cards) <= 2:
        return combine_cards([card_lines(c) for c in cards], gap=" ")
    line_sets = [card_sliver_lines(c) for c in cards[:-1]] + [card_lines(cards[-1])]
    return combine_cards(line_sets, gap="")


def render_progress_bar(fraction, width=PROGRESS_BAR_WIDTH):
    fraction = max(0.0, min(1.0, fraction))
    filled = round(fraction * width)
    return "[" + "█" * filled + "░" * (width - filled) + "]"


class GameUI:
    """Wraps a curses window with fixed regions so the display updates in
    place instead of scrolling: bankroll/settings stay pinned at the top,
    and the dealer/player hands rewrite themselves as the round progresses.
    """
    ROW_TITLE = 0
    ROW_BANKROLL = 2
    ROW_DAS = 3
    ROW_COUNT = 4
    ROW_SHOE = 5
    ROW_DEALER_LABEL = 7
    ROW_DEALER_CARDS = 8  # occupies CARD_HEIGHT lines
    ROW_PLAYER_LABEL = ROW_DEALER_CARDS + CARD_HEIGHT + 1
    ROW_PLAYER_HANDS = ROW_PLAYER_LABEL + 1  # occupies HAND_BLOCK_HEIGHT lines (hands sit side by side)
    ROW_MESSAGE = ROW_PLAYER_HANDS + HAND_BLOCK_HEIGHT + 1  # occupies MAX_HANDS+1 lines
    ROW_PROMPT = ROW_MESSAGE + MAX_HANDS + 2

    MIN_ROWS = ROW_PROMPT + 2
    MIN_COLS = 100

    HAND_GAP = 3  # spaces between adjacent hands

    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.stdscr.clear()
        self.count_visible = True
        self._last_count = 0
        self._write(self.ROW_TITLE, 0, "BLACKJACK", curses.A_BOLD)
        self._write(self.ROW_DEALER_LABEL, 0, "Dealer:", curses.A_UNDERLINE)
        self._write(self.ROW_PLAYER_LABEL, 0, "Your hand(s):", curses.A_UNDERLINE)
        self.stdscr.refresh()

    def _write(self, row, col, text, attr=0):
        self.stdscr.move(row, col)
        self.stdscr.clrtoeol()
        self.stdscr.addstr(row, col, text, attr)

    def set_bankroll(self, amount):
        self._write(self.ROW_BANKROLL, 0, f"Bankroll: {amount:.2f}", curses.A_BOLD)
        self.stdscr.refresh()

    def set_das(self, enabled):
        self._write(self.ROW_DAS, 0, f"Double After Split (DAS): {'On' if enabled else 'Off'}")
        self.stdscr.refresh()

    def set_count(self, count):
        self._last_count = count
        if self.count_visible:
            self._write(self.ROW_COUNT, 0, f"Count: {count:+d}")
        else:
            self._write(self.ROW_COUNT, 0, "Count: hidden (press 'c' to show)")
        self.stdscr.refresh()

    def toggle_count(self):
        self.count_visible = not self.count_visible
        self.set_count(self._last_count)

    def set_shoe_progress(self, shoe):
        bar = render_progress_bar(shoe.remaining_fraction())
        self._write(self.ROW_SHOE, 0, f"Shoe: {bar}")
        self.stdscr.refresh()

    def update_shoe_display(self, shoe):
        """Refreshes both the visible count and the shoe progress bar together,
        since both change whenever cards are drawn/revealed."""
        self.set_count(shoe.visible_count)
        self.set_shoe_progress(shoe)

    def show_dealer(self, cards, hide_first=False):
        if hide_first:
            line_sets = [card_back_lines()] + [card_lines(c) for c in cards[1:]]
            lines = combine_cards(line_sets, gap=" ")
        else:
            lines = render_hand_art(cards)
        for j, line in enumerate(lines):
            self._write(self.ROW_DEALER_CARDS + j, 0, line)
        self.stdscr.refresh()

    def show_player_hands(self, hands, active_index=None):
        if not hands:
            for j in range(HAND_BLOCK_HEIGHT):
                self._write(self.ROW_PLAYER_HANDS + j, 0, "")
            self.stdscr.refresh()
            return

        multiple = len(hands) > 1
        x = 0
        for i, hand in enumerate(hands):
            art = render_hand_art(hand.cards)
            width = len(art[0])
            marker = "-> " if i == active_index else "   "
            label = f"Hand {i + 1}" if multiple else ""
            # Writing at x=0 for the first hand clears the whole row first,
            # so any wider/leftover content from a previous frame is wiped.
            self._write(self.ROW_PLAYER_HANDS, x, f"{marker}{label}" if label else "")
            for j, line in enumerate(art):
                self._write(self.ROW_PLAYER_HANDS + 1 + j, x, line)
            x += width + self.HAND_GAP
        self.stdscr.refresh()

    def show_message(self, lines):
        if isinstance(lines, str):
            lines = [lines]
        for i in range(MAX_HANDS + 1):
            row = self.ROW_MESSAGE + i
            self._write(row, 0, lines[i] if i < len(lines) else "")
        self.stdscr.refresh()

    def clear_message(self):
        self.show_message([])

    def prompt(self, text):
        self._write(self.ROW_PROMPT, 0, text + " ")
        self.stdscr.refresh()
        raw = self.stdscr.getstr(self.ROW_PROMPT, len(text) + 1)
        self._write(self.ROW_PROMPT, 0, "")
        self.stdscr.refresh()
        return raw.decode().strip()


def get_initial_bankroll(ui):
    while True:
        raw = ui.prompt("Enter starting bankroll:")
        try:
            amount = float(raw)
        except ValueError:
            ui.show_message("Please enter a valid number.")
            continue
        if amount <= 0:
            ui.show_message("Bankroll must be positive.")
            continue
        ui.clear_message()
        return amount


def get_das_setting(ui):
    answer = ui.prompt("Allow double after split (DAS)? (Y/n):")
    return answer.lower() != 'n'


def get_bet(ui, player):
    while True:
        raw = ui.prompt("Place bet (or 'c' to toggle count):")
        if raw.lower() == 'c':
            ui.toggle_count()
            continue
        try:
            amount = float(raw)
        except ValueError:
            ui.show_message("Please enter a valid number.")
            continue
        if amount <= 0:
            ui.show_message("Bet must be positive.")
        elif amount > player.bankroll:
            ui.show_message("You can't bet more than your bankroll.")
        else:
            ui.clear_message()
            return amount


def get_action(ui, can_double, can_split):
    prompt = "(H)it, (S)tand"
    valid = ['h', 's']
    if can_double:
        prompt += ", (D)ouble down"
        valid.append('d')
    if can_split:
        prompt += ", s(P)lit"
        valid.append('p')
    prompt += ", (C) toggle count:"

    while True:
        action = ui.prompt(prompt).lower()
        if action == 'c':
            ui.toggle_count()
            continue
        if action in valid:
            ui.clear_message()
            return action
        ui.show_message("Invalid action, try again.")


def play_hand_turn(ui, player, dealer, shoe, hand_index, das_allowed):
    """Plays out a single hand's actions. Returns True if the hand was just
    split (so the caller should replay this index, now holding one of the
    resulting hands), otherwise False when the hand is done acting."""
    hand = player.hands[hand_index]

    if hand.is_split_aces:
        # Standard rule: split aces get exactly one card and no further action.
        return False

    while True:
        can_double = (
            len(hand.cards) == 2
            and player.bankroll >= hand.bet_amt
            and (not hand.is_split_hand or das_allowed)
        )
        can_split = hand.can_split() and player.bankroll >= hand.bet_amt and len(player.hands) < MAX_HANDS

        ui.show_player_hands(player.hands, active_index=hand_index)
        action = get_action(ui, can_double, can_split)

        if action == 'p':
            player.split(hand_index, shoe)
            ui.set_bankroll(player.bankroll)
            ui.update_shoe_display(shoe)
            return True

        if action == 'd':
            player.double(hand_index, dealer.deal_card(shoe))
            ui.update_shoe_display(shoe)
            ui.set_bankroll(player.bankroll)
            ui.show_player_hands(player.hands, active_index=hand_index)
            return False

        if action == 'h':
            player.hit(hand_index, dealer.deal_card(shoe))
            ui.update_shoe_display(shoe)
            ui.show_player_hands(player.hands, active_index=hand_index)
            if hand.is_busted() or hand.value == 21:
                return False
            continue

        if action == 's':
            return False


def player_turn(ui, player, dealer, shoe, das_allowed):
    i = 0
    while i < len(player.hands):
        split_happened = play_hand_turn(ui, player, dealer, shoe, i, das_allowed)
        if not split_happened:
            i += 1
    ui.show_player_hands(player.hands)


def dealer_turn(ui, dealer, shoe):
    hand = dealer.hands[0]
    shoe.reveal_card(hand.cards[0])
    ui.show_dealer(hand.cards)
    while hand.value < 17:
        dealer.hit(0, dealer.deal_card(shoe))
        ui.show_dealer(hand.cards)
    ui.update_shoe_display(shoe)


def resolve_hand(player_hand, dealer_hand):
    if player_hand.is_busted():
        return f"You went bust! You lose {player_hand.bet_amt}", 0
    if dealer_hand.is_busted() or dealer_hand.value < player_hand.value:
        payout = player_hand.bet_amt * 2
        return f"You win {payout}!", payout
    if dealer_hand.value == player_hand.value:
        return "Push", player_hand.bet_amt
    return f"You lose {player_hand.bet_amt}!", 0


def settle_round(ui, player, dealer):
    multiple_hands = len(player.hands) > 1
    lines = []
    for idx, hand in enumerate(player.hands):
        label = f"Hand {idx + 1}: " if multiple_hands else ""
        text, payout = resolve_hand(hand, dealer.hands[0])
        lines.append(f"{label}{text}")
        if payout:
            player.win(payout)
    ui.show_message(lines)
    ui.set_bankroll(player.bankroll)


def play_round(ui, player, dealer, shoe, das_allowed):
    ui.clear_message()
    player.hands = []
    dealer.hands = []
    ui.show_dealer([])
    ui.show_player_hands([])

    bet_amt = get_bet(ui, player)

    dealer.hands.append(dealer.deal_hand(shoe, hole_card=True))
    player.hands.append(dealer.deal_hand(shoe))
    ui.update_shoe_display(shoe)
    player.bet(0, bet_amt)
    ui.set_bankroll(player.bankroll)

    player_hand = player.hands[0]
    dealer_hand = dealer.hands[0]

    # Dealer natural blackjack
    if dealer_hand.is_blackjack():
        ui.show_dealer(dealer_hand.cards)
        shoe.reveal_card(dealer_hand.cards[0])
        ui.update_shoe_display(shoe)
        ui.show_player_hands([player_hand])
        if player_hand.is_blackjack():
            ui.show_message("Both have blackjack. Push")
            player.win(player_hand.bet_amt)
        else:
            ui.show_message(f"Dealer blackjack! You lose {player_hand.bet_amt}")
        ui.set_bankroll(player.bankroll)

        ui.prompt("Press Enter to continue...")
        return

    ui.show_dealer(dealer_hand.cards, hide_first=True)
    ui.show_player_hands([player_hand])

    # Player natural blackjack - dealer doesn't reveal hole card
    if player_hand.is_blackjack():
        winnings = player_hand.bet_amt * 2.5
        ui.show_message(f"Blackjack! You win {winnings}!")
        player.win(winnings)
        ui.set_bankroll(player.bankroll)
        ui.prompt("Press Enter to continue...")
        return

    player_turn(ui, player, dealer, shoe, das_allowed)

    # No need to play out the dealer's hand if every player hand busted.
    if any(not hand.is_busted() for hand in player.hands):
        dealer_turn(ui, dealer, shoe)
    else:
        ui.show_dealer(dealer.hands[0].cards)

    settle_round(ui, player, dealer)
    ui.prompt("Press Enter to continue...")


def main(stdscr):
    curses.curs_set(1)
    curses.echo()

    ui = GameUI(stdscr)
    bankroll = get_initial_bankroll(ui)

    player = Player()
    player.bankroll = bankroll
    ui.set_bankroll(player.bankroll)

    dealer = Dealer()
    shoe = Shoe(6)
    ui.update_shoe_display(shoe)

    das_allowed = get_das_setting(ui)
    ui.set_das(das_allowed)

    while player.bankroll > 0:
        if len(shoe.cards) < shoe.total_cards / 2:  # new shoe once less than half remains
            ui.show_message("New shoe.")
            shoe = Shoe(6)
            ui.update_shoe_display(shoe)
        play_round(ui, player, dealer, shoe, das_allowed)
        ui.update_shoe_display(shoe)

    ui.show_message("You're out of money. Game over! Press Enter to exit.")
    ui.prompt("")


if __name__ == "__main__":
    import shutil

    cols, rows = shutil.get_terminal_size()
    if rows < GameUI.MIN_ROWS or cols < GameUI.MIN_COLS:
        print(
            f"Terminal is {cols}x{rows}, but this game needs at least "
            f"{GameUI.MIN_COLS}x{GameUI.MIN_ROWS} to show the card art. "
            "Please resize/maximize your terminal and try again."
        )
    else:
        curses.wrapper(main)
