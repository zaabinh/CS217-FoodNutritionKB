"""Tìm kiếm chùm (beam search) ghép món thành bữa, ghép bữa thành thực đơn một ngày.

Module này chỉ làm việc trên số liệu đã chuẩn bị sẵn: không đọc CSTT và không kết
luận món nào hợp lệ. Kết quả là các phương án đề xuất để engine kiểm chứng.

Vì sao chia tầng theo năng lượng: nếu chỉ giữ các phương án tốt nhất về mục tiêu,
chùm sẽ dồn vào những bữa quá lớn hoặc quá nhỏ và tới bữa tối không còn cách nào
đạt đủ năng lượng. Chia phương án thành các khoảng năng lượng rồi giữ lại vài
phương án tốt nhất trong từng khoảng giúp luôn còn đường về mục tiêu.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Callable, NamedTuple

BIN = 0.025              # độ rộng một khoảng năng lượng, tính theo mục tiêu cả ngày
MEAL_WIDTH = 30          # số phương án giữ lại trong mỗi khoảng khi ghép bữa
DAY_WIDTH = 30           # số phương án giữ lại trong mỗi khoảng khi ghép ngày
PER_MAIN = 6             # trong một khoảng, số phương án tối đa có cùng món chính
SPARE_WIDTH, PER_DISH = 15, 3    # mỗi khoảng giữ thêm 15 phương án mà không món nào xuất hiện quá 3 lần
NEAREST_SLACK = 0.05     # khi không đủ năng lượng: chỉ xét phương án kém phương án sát nhất tối đa mức này


class Combo(NamedTuple):
    """Một nhóm món kèm khẩu phần, với các tổng đã cộng dồn. Tập hợp được ghi bằng bit."""
    items: tuple         # ((id món, khẩu phần), ...)
    dishes: int
    roles: frozenset
    energy: float
    goal: float
    macros: tuple        # kcal từ (đạm, béo, bột đường)
    likes: int
    dislikes: int
    groups: int

    def join(self, other: "Combo") -> "Combo":
        return Combo(self.items + other.items, self.dishes | other.dishes, self.roles | other.roles,
                     self.energy + other.energy, self.goal + other.goal,
                     (self.macros[0] + other.macros[0], self.macros[1] + other.macros[1], self.macros[2] + other.macros[2]),
                     self.likes | other.likes, self.dislikes | other.dislikes, self.groups | other.groups)


EMPTY = Combo((), 0, frozenset(), 0.0, 0.0, (0.0, 0.0, 0.0), 0, 0, 0)


@dataclass
class Wishes:
    """Điều kiện tìm kiếm, lấy từ CSTT và hồ sơ người dùng."""
    target: float | None                        # năng lượng cả ngày; None khi không ước tính được
    band: tuple = (0.9, 1.1)                    # khoảng được coi là đủ năng lượng
    tolerance: float = 0.0                      # chênh dưới mức này về mục tiêu thì coi là ngang nhau
    aim: str = "more"                           # more: càng nhiều càng tốt; energy: sát mức năng lượng;
                                                # range: lượng chất trong khoảng; share: tỷ lệ năng lượng trong khoảng
    goal_range: tuple = (0.0, 0.0)              # khoảng cần đạt của range, share
    goal_macro: int = 0                         # share: vị trí của chất trong macros
    macro_ranges: tuple = ()                    # khoảng khuyến nghị của từng chất, cùng thứ tự với macros
    macro_limits: tuple = ()                    # mức tối thiểu, tối đa chấp nhận được
    repeatable: dict = field(default_factory=dict)      # món được lặp trong ngày (cơm trắng) -> bit của món đó


@dataclass
class Pattern:
    """Một khuôn bữa: phần bắt buộc đã ghép sẵn (món chính đứng đầu), các món kèm và số món tối đa."""
    bases: list[Combo]
    extras: list[Combo]
    max_dishes: int


@dataclass
class Slot:
    """Một bữa: các khuôn dùng được và phần năng lượng của bữa trong ngày."""
    key: str
    patterns: list[Pattern]
    share: tuple


@dataclass
class Outcome:
    plans: list[tuple] = field(default_factory=list)      # mỗi phương án là (bữa 1, bữa 2, bữa 3)
    meals: dict = field(default_factory=dict)             # số bữa ứng viên theo khung bữa
    checked: int = 0                                      # số tổ hợp đã xét


def bits(mask: int) -> int:
    return mask.bit_count()


def within(shares, ranges) -> int:
    """Số chất nằm trong khoảng cho trước."""
    count = 0
    for share, (low, high) in zip(shares, ranges):
        if low <= share <= high:
            count += 1
    return count


def macro_shares(combo: Combo) -> tuple:
    protein, fat, carbohydrate = combo.macros
    total = protein + fat + carbohydrate
    return (protein / total, fat / total, carbohydrate / total) if total else ()


def shortfall(c: Combo, wishes: Wishes, best: float, final: bool) -> float:
    """Phương án còn cách mục tiêu bao xa, tính theo tỷ lệ; 0 là đạt.

    Khi chưa ghép đủ ba bữa, lượng chất được quy về cả ngày theo phần năng lượng đã có.
    """
    if wishes.aim == "energy":
        return abs(c.energy - wishes.target) / wishes.target if final and wishes.target else 0.0
    if wishes.aim == "more":
        return (best - c.goal) / best if best else 0.0
    low, high = wishes.goal_range
    if wishes.aim == "share":
        shares = macro_shares(c)
        value = shares[wishes.goal_macro] if shares else 0.0
    else:
        value = c.goal if final or not wishes.target or not c.energy else c.goal * wishes.target / c.energy
    return max(low - value, value - high, 0.0) / low if low else 0.0


def quality(wishes: Wishes, best: float, final: bool) -> Callable[[Combo], tuple]:
    """Khóa xếp phương án, lớn hơn là tốt hơn; cùng thứ tự ưu tiên với các luật xếp hạng."""
    def key(c: Combo) -> tuple:
        shares, gap = macro_shares(c), shortfall(c, wishes, best, final)
        tier = -int(gap / wishes.tolerance) if wishes.tolerance else -gap
        return (within(shares, wishes.macro_limits), tier, bits(c.likes) - bits(c.dislikes), bits(c.groups),
                within(shares, wishes.macro_ranges), -gap)
    return key


def prune(combos: list[Combo], wishes: Wishes, width: int, diverse: bool = False) -> list[Combo]:
    """Giữ ``width`` phương án tốt nhất trong mỗi khoảng năng lượng.

    ``diverse`` dùng khi ghép bữa: nếu chỉ giữ phương án tốt nhất thì các bữa giữ lại dễ có chung
    một món canh hay món rau, rồi bữa tối không còn cách nào tránh lặp món của bữa trưa.
    """
    bins = defaultdict(list)
    for c in combos:
        bins[int(c.energy / (wishes.target * BIN)) if wishes.target else 0].append(c)
    kept = []
    for members in bins.values():
        key = quality(wishes, max(c.goal for c in members), final=False)
        members.sort(key=lambda c: (key(c), c.items), reverse=True)
        if diverse:
            best = _limit(members, width, PER_MAIN, lambda c: c.items[:1])
            spare = _limit(members, SPARE_WIDTH, PER_DISH, lambda c: [i for i in c.items if i[0] not in wishes.repeatable])
            kept.extend(dict.fromkeys(best + spare))
        else:
            kept.extend(members[:width])
    return kept


def _limit(members: list[Combo], width: int, most: int, dishes_of: Callable) -> list[Combo]:
    """Lấy theo thứ tự cho đủ ``width``, mỗi món trong ``dishes_of`` xuất hiện tối đa ``most`` lần."""
    seen, kept = defaultdict(int), []
    for c in members:
        dishes = [dish for dish, _ in dishes_of(c)]
        if all(seen[d] < most for d in dishes):
            kept.append(c)
            if len(kept) == width:
                break
            for d in dishes:
                seen[d] += 1
    return kept


def build_meals(slot: Slot, wishes: Wishes) -> tuple[list[Combo], int]:
    """Ghép phần bắt buộc của từng khuôn với các món kèm khác vai trò."""
    ceiling = slot.share[1] * wishes.target if wishes.target else float("inf")
    fitting = any(c.energy <= ceiling for p in slot.patterns for c in p.bases)
    found, checked = [], 0
    for pattern in slot.patterns:
        level = [c for c in pattern.bases if c.energy <= ceiling or not fitting]
        found.extend(level)
        checked += len(level)
        for _ in range(pattern.max_dishes - (len(level[0].items) if level else pattern.max_dishes)):
            pairs = _add_one_dish(prune(level, wishes, MEAL_WIDTH, diverse=True), pattern.extras, ceiling)
            checked += len(pairs)
            # cùng món, cùng năng lượng nhưng khác thứ tự thêm món là một bữa
            level = list({(c.dishes, c.energy): c for c in pairs}.values())
            found.extend(level)
    return _fit_share(found, slot, wishes), checked


def _add_one_dish(combos: list[Combo], extras: list[Combo], ceiling: float) -> list[Combo]:
    return [c.join(e) for c in combos for e in extras
            if c.energy + e.energy <= ceiling and not (c.dishes & e.dishes or c.roles & e.roles)]


def _fit_share(meals: list[Combo], slot: Slot, wishes: Wishes) -> list[Combo]:
    """Chỉ giữ bữa có năng lượng đúng phần của nó; không có thì lấy các bữa gần nhất."""
    if not wishes.target:
        return prune(meals, wishes, MEAL_WIDTH * 4, diverse=True)
    low, high = (s * wishes.target for s in slot.share)
    fitting = [m for m in meals if low <= m.energy <= high]
    if not fitting:
        meals.sort(key=lambda m: max(low - m.energy, m.energy - high))
        fitting = meals[:MEAL_WIDTH]
    return prune(fitting, wishes, MEAL_WIDTH, diverse=True)


def off_band(energy: float, wishes: Wishes) -> float:
    """Mức lệch khỏi khoảng đủ năng lượng; 0 nếu nằm trong khoảng hoặc không có mục tiêu."""
    if not wishes.target:
        return 0.0
    ratio = energy / wishes.target
    return max(wishes.band[0] - ratio, ratio - wishes.band[1], 0.0)


def plan_day(slots: list[Slot], wishes: Wishes, limit: int = 40) -> Outcome:
    """Trả về tối đa ``limit`` thực đơn đề xuất, tốt nhất đứng trước. Chỉ món ở wishes.repeatable được lặp trong ngày."""
    out = Outcome()
    options = []
    for slot in slots:
        meals, checked = build_meals(slot, wishes)
        options.append(meals)
        out.meals[slot.key] = len(meals)
        out.checked += checked
    if not all(options):
        return out

    once = ~sum(wishes.repeatable.values())              # các bit không được trùng giữa hai bữa
    # mỗi trạng thái là (tổng cộng dồn, các bữa đã chọn)
    states = {m: (m,) for m in options[0]}
    for position, meals in enumerate(options[1:], 2):
        grown = {}
        for total, chosen in states.items():
            for meal in meals:
                if not total.dishes & meal.dishes & once:
                    grown[total.join(meal)] = (*chosen, meal)
        out.checked += len(states) * len(meals)
        final = position == len(options)
        kept = _closest_to_band(grown, wishes, limit) if final else prune(list(grown), wishes, DAY_WIDTH)
        states = {total: grown[total] for total in kept}
    out.plans = list(states.values())
    return out


def _closest_to_band(totals, wishes: Wishes, limit: int) -> list[Combo]:
    """Chọn thực đơn cuối, mỗi bộ món chỉ giữ một cách chia khẩu phần.

    Có thực đơn đủ năng lượng thì chỉ lấy trong số đó; không có thì lấy các thực đơn sát nhất,
    không đánh đổi năng lượng lấy mục tiêu khi năng lượng vốn đã thiếu.
    """
    if not totals:
        return []
    gaps = {c: off_band(c.energy, wishes) for c in totals}
    nearest = min(gaps.values())
    allowed = nearest + NEAREST_SLACK if nearest else 0
    members = [c for c, gap in gaps.items() if gap <= allowed]
    key = quality(wishes, max(c.goal for c in members), final=True)
    ranked, seen = [], set()
    for c in sorted(members, key=lambda c: (key(c), c.items), reverse=True):
        if c.dishes not in seen:
            seen.add(c.dishes)
            ranked.append(c)
    # một nửa là thực đơn tốt nhất, nửa còn lại ưu tiên món chưa xuất hiện để người dùng có lựa chọn khác hẳn
    best = ranked[:limit // 2]
    varied = _limit(ranked, limit, PER_DISH, lambda c: [i for i in c.items if i[0] not in wishes.repeatable])
    return list(dict.fromkeys(best + varied + ranked[:limit]))[:limit]
