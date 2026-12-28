"""Stages 1 to 5 of the ranked list of step 4.2: from purchases to twelve products.

For one week and the customers who bought in it, this file does what plan.py lists:

    1  Sources    gather_candidates   products that might fit each customer, from three places
    2  Hydrator   (the same function)  what is known about each of them before the week
    3  Filter     still_on_sale       drop products that sold nothing in the last four weeks
    4  Scorer     train, chances      a model gives each product a chance of being bought
    5  Selector   the_lists           the twelve with the highest chance are the list

The sixth stage, writing the lists to the warehouse, is in rank_products.py.

Everything is worked out from purchases before the first day of the week, the cut-off date
of the list. Only one function reads what was bought in the week itself: was_bought, which
gives the model its answers for the weeks it learns from. The job never calls it for a week
of the lists.

The purchases are held as arrays of whole numbers, and a "candidate" is a pair of a customer
and a product. Such a pair is packed into one whole number, customer times the number of
products plus product, so that pairs can be sorted, compared and looked up quickly.

tests/test_ranked_lists.py works every candidate, every input and every list out a second
time, in plain Python and row by row, and compares.
"""

from __future__ import annotations

from dataclasses import dataclass

import lightgbm
import numpy as np

from retail.recommend.plan import (
    BEST_SELLER_WEEKS,
    LEARNING_RATE,
    LEAVES,
    LIST_PLACES,
    ON_SALE_WEEKS,
    ONE_IN,
    OWN_PRODUCTS_AT_MOST,
    OWN_WEEKS,
    PARTNERS_OF_A_PRODUCT,
    SEED,
    SHARE_OF_INPUTS,
    SHARE_OF_ROWS,
    SMALLEST_LEAF,
    THREADS,
    TOGETHER_AT_LEAST,
    TOGETHER_PRODUCTS_AT_MOST,
    TOGETHER_WEEKS,
    TREES,
)

# What the model is told about a candidate: a customer, a product and a week. Every input
# is a whole number, worked out from purchases before the week. The groups are for the
# read-out of what the model leans on.
ABOUT_BOTH = "The customer and this product"
ABOUT_TOGETHER = "Bought together"
ABOUT_THE_PRODUCT = "How the product sells"
ABOUT_THE_CUSTOMER = "How much the customer buys"
ABOUT_THE_KIND = "The customer and this kind of product"
GROUPS = (ABOUT_BOTH, ABOUT_TOGETHER, ABOUT_THE_PRODUCT, ABOUT_THE_CUSTOMER, ABOUT_THE_KIND)
INPUTS: dict[str, str] = {
    # In the 52 weeks before the week: how many pieces of the product the customer bought,
    # on how many days, how many days ago for the last time, and at which place it stands
    # among the customer's own products in the order of "Buy again". Empty where the
    # customer did not buy the product.
    "own_pieces": ABOUT_BOTH,
    "own_days": ABOUT_BOTH,
    "days_since_own_purchase": ABOUT_BOTH,
    "own_place": ABOUT_BOTH,
    # On how many shopping days of the last 13 weeks any customer bought the product
    # together with one of this customer's own products, added up over those own products.
    # With how many of the own products it was bought together. And its place among the
    # products that this source brings for the customer.
    "together_times": ABOUT_TOGETHER,
    "together_links": ABOUT_TOGETHER,
    "together_place": ABOUT_TOGETHER,
    # How many pieces of the product were sold in the last week, the last 4 and the last
    # 13 weeks. How many different customers bought it in the last 4 and the last 13 weeks.
    # Of a thousand customers who bought it in the last 13 weeks, how many bought it on
    # more than one day. Its place on the best-seller list. The days since its first sale.
    "pieces_last_week": ABOUT_THE_PRODUCT,
    "pieces_last_4_weeks": ABOUT_THE_PRODUCT,
    "pieces_last_13_weeks": ABOUT_THE_PRODUCT,
    "buyers_last_4_weeks": ABOUT_THE_PRODUCT,
    "buyers_last_13_weeks": ABOUT_THE_PRODUCT,
    "bought_again_per_1000": ABOUT_THE_PRODUCT,
    "best_seller_place": ABOUT_THE_PRODUCT,
    "days_on_sale": ABOUT_THE_PRODUCT,
    # In the 52 weeks before the week: how many different products the customer bought, how
    # many pieces, on how many days, and how many days ago for the last time.
    "customer_products": ABOUT_THE_CUSTOMER,
    "customer_pieces": ABOUT_THE_CUSTOMER,
    "customer_days": ABOUT_THE_CUSTOMER,
    "customer_days_since_last_purchase": ABOUT_THE_CUSTOMER,
    # How many pieces the customer bought in the 52 weeks of other products of the same
    # design (the same product in another colour), of the same type (such as trousers) and
    # of the same department.
    "own_pieces_same_design": ABOUT_THE_KIND,
    "own_pieces_same_type": ABOUT_THE_KIND,
    "own_pieces_same_department": ABOUT_THE_KIND,
}
INPUT_NAMES = tuple(INPUTS)
# An input that says nothing about a candidate is left empty. The model can deal with that.
EMPTY = np.nan
# Days are counted from the first day of the data, and no count of days reaches this.
MORE_DAYS_THAN_THE_DATA_HAS = 100_000
# The pairs of one stretch of shopping days are worked out together, at most about this
# many at a time, so that they fit into the memory of the machine.
PAIRS_AT_A_TIME = 10_000_000


@dataclass(frozen=True)
class Products:
    """The products table, in the order of the product numbers.

    A product is known by its place in this order, from 0: the lower the product number,
    the lower the place. So "the lower product number first" is "the lower place first".
    """

    article_ids: np.ndarray
    # Three ways to say what kind of product it is, each as a code from 0.
    design: np.ndarray
    kind: np.ndarray
    department: np.ndarray

    def __len__(self) -> int:
        return len(self.article_ids)


def the_products(
    article_ids: np.ndarray, design: np.ndarray, kind: np.ndarray, department: np.ndarray
) -> Products:
    """The products in the order of their numbers, with each kind as a code from 0."""
    order = np.argsort(article_ids, kind="stable")
    codes = [
        np.unique(np.asarray(values)[order], return_inverse=True)[1]
        for values in (design, kind, department)
    ]
    return Products(np.asarray(article_ids, dtype=np.int64)[order], *codes)


@dataclass(frozen=True)
class Purchases:
    """Every piece that the job has read, one row each, in the order of the days."""

    customer: np.ndarray
    # The place of the product in Products.
    product: np.ndarray
    # The days since the first day of the data.
    day: np.ndarray
    # For each product by its place: the first day on which it was sold in these rows.
    first_day: np.ndarray

    def between(self, first_day: int, day_after: int) -> slice:
        """The rows of the days from first_day up to the day before day_after."""
        start, stop = np.searchsorted(self.day, [first_day, day_after])
        return slice(int(start), int(stop))


def the_purchases(
    customer_keys: np.ndarray, article_ids: np.ndarray, days: np.ndarray, products: Products
) -> Purchases:
    """The purchases in the order of the days, with each product as its place."""
    place = np.searchsorted(products.article_ids, article_ids)
    if len(article_ids) and (
        place.max() >= len(products) or not np.array_equal(products.article_ids[place], article_ids)
    ):
        raise ValueError("A purchase names a product that the products table does not have.")
    order = np.argsort(days, kind="stable")
    product, day = place.astype(np.int64)[order], np.asarray(days, dtype=np.int64)[order]
    # The rows are in the order of the days, so the first row of a product is its first sale.
    first_day = np.full(len(products), MORE_DAYS_THAN_THE_DATA_HAS, dtype=np.int64)
    sold, first_row = np.unique(product, return_index=True)
    first_day[sold] = day[first_row]
    return Purchases(np.asarray(customer_keys, dtype=np.int64)[order], product, day, first_day)


# ----------------------------------------------------------------------------------------
# Small tools for arrays that are sorted into groups
# ----------------------------------------------------------------------------------------


def starts_of_groups(sorted_values: np.ndarray) -> np.ndarray:
    """Where each run of equal values begins, in an array that is sorted."""
    if len(sorted_values) == 0:
        return np.zeros(0, dtype=np.int64)
    return np.flatnonzero(np.r_[True, sorted_values[1:] != sorted_values[:-1]])


def place_in_group(sorted_groups: np.ndarray) -> np.ndarray:
    """1, 2, 3 and so on within each run of equal values of an array sorted by group."""
    count = len(sorted_groups)
    if count == 0:
        return np.zeros(0, dtype=np.int64)
    first = np.r_[True, sorted_groups[1:] != sorted_groups[:-1]]
    start = np.maximum.accumulate(np.where(first, np.arange(count), 0))
    return np.arange(count) - start + 1


def found_in(sorted_keys: np.ndarray, wanted: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For each wanted key: is it among the sorted keys, and at which place."""
    if len(sorted_keys) == 0:
        return np.zeros(len(wanted), dtype=bool), np.zeros(len(wanted), dtype=np.int64)
    place = np.minimum(np.searchsorted(sorted_keys, wanted), len(sorted_keys) - 1)
    return sorted_keys[place] == wanted, place


def added_up(keys: np.ndarray, numbers: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The different keys in order, and the sum of the numbers of each key."""
    order = np.argsort(keys, kind="stable")
    keys, numbers = keys[order], numbers[order]
    starts = starts_of_groups(keys)
    if len(starts) == 0:
        return keys, numbers.astype(np.int64)
    return keys[starts], np.add.reduceat(numbers.astype(np.int64), starts)


# ----------------------------------------------------------------------------------------
# Stage 1, source "Best-sellers", and what else is known about a product before the week
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ProductsBefore:
    """What the purchases before a week say about each product, by its place."""

    pieces_last_week: np.ndarray
    pieces_last_4_weeks: np.ndarray
    pieces_last_13_weeks: np.ndarray
    buyers_last_4_weeks: np.ndarray
    buyers_last_13_weeks: np.ndarray
    # How many of the buyers of the last 13 weeks bought the product on more than one day.
    buyers_again_last_13_weeks: np.ndarray
    # The first day on which the product was sold, as far as the data goes back. A product
    # that was not sold before the week has a day that the data never reaches.
    first_day: np.ndarray
    # The products of the best-seller list of the week, from place 1 on.
    best_sellers: np.ndarray


def products_before(purchases: Purchases, products: Products, cut_off: int) -> ProductsBefore:
    """Count what each product sold in the weeks before the cut-off date."""
    how_many = len(products)

    def pieces(weeks: int) -> np.ndarray:
        rows = purchases.between(cut_off - 7 * weeks, cut_off)
        return np.bincount(purchases.product[rows], minlength=how_many)

    def buyers(weeks: int) -> tuple[np.ndarray, np.ndarray]:
        """How many customers bought each product, and how many on more than one day."""
        rows = purchases.between(cut_off - 7 * weeks, cut_off)
        pair = purchases.customer[rows] * how_many + purchases.product[rows]
        on_a_day = np.unique(pair * MORE_DAYS_THAN_THE_DATA_HAS + purchases.day[rows])
        pair_of_day = on_a_day // MORE_DAYS_THAN_THE_DATA_HAS
        starts = starts_of_groups(pair_of_day)
        days = np.diff(np.r_[starts, len(pair_of_day)])
        product = pair_of_day[starts] % how_many
        return (
            np.bincount(product, minlength=how_many),
            np.bincount(product[days > 1], minlength=how_many),
        )

    last_week = pieces(BEST_SELLER_WEEKS)
    # The best-seller list of step 4.1: the most pieces first, then the lower product number.
    in_order = np.lexsort((np.arange(how_many), -last_week))[:LIST_PLACES]
    buyers_13, again_13 = buyers(TOGETHER_WEEKS)
    # A first sale from the cut-off date on is not known before the week.
    first_day = np.where(
        purchases.first_day < cut_off, purchases.first_day, MORE_DAYS_THAN_THE_DATA_HAS
    )
    return ProductsBefore(
        pieces_last_week=last_week,
        pieces_last_4_weeks=pieces(ON_SALE_WEEKS),
        pieces_last_13_weeks=pieces(TOGETHER_WEEKS),
        buyers_last_4_weeks=buyers(ON_SALE_WEEKS)[0],
        buyers_last_13_weeks=buyers_13,
        buyers_again_last_13_weeks=again_13,
        first_day=first_day,
        best_sellers=in_order[last_week[in_order] > 0],
    )


# ----------------------------------------------------------------------------------------
# Stage 1, source "Bought together": which products are bought on the same day
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Partners:
    """For each product, the products most often bought on the same day, strongest first."""

    # One row per pair, sorted by the first product and then from the strongest partner on.
    product: np.ndarray
    partner: np.ndarray
    # On how many shopping days of any customer the two were bought together.
    times: np.ndarray
    # For each product by its place: where its rows begin, and how many they are.
    first_row: np.ndarray
    rows: np.ndarray


def partners_before(purchases: Purchases, how_many_products: int, cut_off: int) -> Partners:
    """Count the pairs of products on the shopping days of the 13 weeks before the cut-off.

    A shopping day is everything one customer bought on one day. Two different products on
    it are a pair, once, however many pieces were bought. A pair is kept if it was seen on
    at least two shopping days, and each product keeps its twelve strongest partners. Among
    partners that are level, the one with the lower product number comes first.
    """
    rows = purchases.between(cut_off - 7 * TOGETHER_WEEKS, cut_off)
    shopping_day = purchases.customer[rows] * MORE_DAYS_THAN_THE_DATA_HAS + purchases.day[rows]
    # Each product once on each shopping day, sorted by the shopping day.
    on_a_day = np.unique(shopping_day * how_many_products + purchases.product[rows])
    day_of_row = on_a_day // how_many_products
    product_of_row = on_a_day % how_many_products
    starts = starts_of_groups(day_of_row)
    sizes = np.diff(np.r_[starts, len(day_of_row)])

    # A shopping day with n products holds n times n pairs, counting each product with
    # itself, which is dropped below. The days are taken in stretches, so that the pairs of
    # one stretch fit into memory.
    several = sizes > 1
    starts, sizes = starts[several], sizes[several].astype(np.int64)
    found_pairs, found_times = [], []
    pairs_so_far = np.cumsum(sizes * sizes)
    stretch = pairs_so_far // PAIRS_AT_A_TIME if len(sizes) else pairs_so_far
    for number in np.unique(stretch):
        of_stretch = stretch == number
        start, size = starts[of_stretch], sizes[of_stretch]
        # For each row of these days: itself, as often as its day has products.
        size_of_row = np.repeat(size, size)
        day_of_own_row = np.repeat(np.arange(len(size)), size)
        own_row = np.repeat(start, size) + place_in_group(day_of_own_row) - 1
        left = np.repeat(own_row, size_of_row)
        # And next to it every row of the same day, one after the other.
        first_of_day = np.repeat(np.repeat(start, size), size_of_row)
        right = first_of_day + place_in_group(np.repeat(np.arange(len(own_row)), size_of_row)) - 1
        different = left != right
        pair = (
            product_of_row[left[different]] * how_many_products + product_of_row[right[different]]
        )
        pairs, times = np.unique(pair, return_counts=True)
        found_pairs.append(pairs)
        found_times.append(times)
    if found_pairs:
        pairs, times = added_up(np.concatenate(found_pairs), np.concatenate(found_times))
    else:
        pairs, times = np.zeros(0, dtype=np.int64), np.zeros(0, dtype=np.int64)

    often_enough = times >= TOGETHER_AT_LEAST
    pairs, times = pairs[often_enough], times[often_enough]
    product, partner = pairs // how_many_products, pairs % how_many_products
    # The strongest partner first, and the lower product number among partners that are level.
    order = np.lexsort((partner, -times, product))
    product, partner, times = product[order], partner[order], times[order]
    strongest = place_in_group(product) <= PARTNERS_OF_A_PRODUCT
    product, partner, times = product[strongest], partner[strongest], times[strongest]
    return Partners(
        product,
        partner,
        times,
        first_row=np.searchsorted(product, np.arange(how_many_products)),
        rows=np.bincount(product, minlength=how_many_products),
    )


# ----------------------------------------------------------------------------------------
# Stages 1 and 2: the candidates of the buyers of a week, with their inputs
# ----------------------------------------------------------------------------------------


@dataclass
class Candidates:
    """The candidates of one week: pairs of a customer and a product, with their inputs.

    The rows are sorted by the customer and then by the product number.
    """

    # The customers who bought in the week, in the order of their numbers.
    buyers: np.ndarray
    # For each candidate: the place of its customer among the buyers, and of its product
    # among the products.
    customer: np.ndarray
    product: np.ndarray
    # One row per candidate and one column per input, in the order of INPUT_NAMES.
    inputs: np.ndarray
    # Which of the three sources brought the candidate. A product can come from several.
    from_own: np.ndarray
    from_together: np.ndarray
    from_best_sellers: np.ndarray

    def __len__(self) -> int:
        return len(self.customer)

    def only(self, kept: np.ndarray) -> Candidates:
        """The candidates that are kept, as a new set."""
        return Candidates(
            self.buyers,
            self.customer[kept],
            self.product[kept],
            self.inputs[kept],
            self.from_own[kept],
            self.from_together[kept],
            self.from_best_sellers[kept],
        )


def gather_candidates(
    purchases: Purchases, products: Products, cut_off: int, buyers: np.ndarray
) -> Candidates:
    """Stages 1 and 2 for one week: the candidates of its buyers, each with its inputs.

    buyers are the customers who bought in the week, in the order of their numbers. Nothing
    else about the week is used: every row that is read here is from before the cut-off date.
    """
    how_many = len(products)
    about = products_before(purchases, products, cut_off)
    partners = partners_before(purchases, how_many, cut_off)

    # What the buyers bought in the 52 weeks before the week, product by product.
    rows = purchases.between(cut_off - 7 * OWN_WEEKS, cut_off)
    is_buyer, place = found_in(buyers, purchases.customer[rows])
    customer = place[is_buyer]
    product = purchases.product[rows][is_buyer]
    day = purchases.day[rows][is_buyer]
    pair = customer * how_many + product
    order = np.lexsort((day, pair))
    pair, day = pair[order], day[order]
    starts = starts_of_groups(pair)
    ends = np.r_[starts[1:], len(pair)].astype(np.int64)
    own_pair = pair[starts]
    own_customer, own_product = own_pair // how_many, own_pair % how_many
    own_pieces = ends - starts
    own_last_day = day[ends - 1] if len(starts) else day[:0]
    # A row counts as a new day of its pair if the pair or the day differs from the row before.
    new_day = np.ones(len(pair), dtype=np.int64)
    new_day[1:] = (pair[1:] != pair[:-1]) | (day[1:] != day[:-1])
    own_days = np.add.reduceat(new_day, starts) if len(starts) else day[:0]
    # The order of "Buy again": the most recently bought first, then the one bought in more
    # pieces, then the lower product number.
    in_order = np.lexsort((own_product, -own_pieces, -own_last_day, own_customer))
    own_place = np.empty(len(own_pair), dtype=np.int64)
    own_place[in_order] = place_in_group(own_customer[in_order])

    # About each buyer: products, pieces, shopping days and the last day of the 52 weeks.
    customer_products = np.bincount(own_customer, minlength=len(buyers))
    customer_pieces = np.bincount(own_customer, weights=own_pieces, minlength=len(buyers))
    # The rows are sorted by now, so the customer of a row is read from its pair.
    shopping_days = np.unique((pair // how_many) * MORE_DAYS_THAN_THE_DATA_HAS + day)
    customer_of_day = shopping_days // MORE_DAYS_THAN_THE_DATA_HAS
    customer_days = np.bincount(customer_of_day, minlength=len(buyers))
    customer_last_day = np.zeros(len(buyers), dtype=np.int64)
    np.maximum.at(customer_last_day, customer_of_day, shopping_days % MORE_DAYS_THAN_THE_DATA_HAS)

    # Source "Bought before": the first 24 own products of each buyer.
    on_the_list = own_place <= OWN_PRODUCTS_AT_MOST
    from_own = own_pair[on_the_list]

    # Source "Bought together": the partners of those own products. A partner counts with
    # the shopping days of every own product it was bought together with, added up.
    of_customer, of_product = own_customer[on_the_list], own_product[on_the_list]
    how_many_partners = partners.rows[of_product]
    partner_row = np.repeat(partners.first_row[of_product], how_many_partners) + (
        place_in_group(np.repeat(np.arange(len(of_product)), how_many_partners)) - 1
    )
    linked = np.repeat(of_customer, how_many_partners) * how_many + partners.partner[partner_row]
    together_pair, together_times = added_up(linked, partners.times[partner_row])
    _, together_links = added_up(linked, np.ones(len(linked), dtype=np.int64))
    # Only products that are not already there as own products, the strongest first, then
    # the lower product number. At most 24 of them.
    is_new = ~found_in(from_own, together_pair)[0]
    new_pair, new_times = together_pair[is_new], together_times[is_new]
    by_strength = np.lexsort((new_pair % how_many, -new_times, new_pair // how_many))
    new_place = np.empty(len(new_pair), dtype=np.int64)
    new_place[by_strength] = place_in_group((new_pair // how_many)[by_strength])
    chosen = new_place <= TOGETHER_PRODUCTS_AT_MOST
    from_together, together_place = new_pair[chosen], new_place[chosen]

    # Source "Best-sellers": the best-seller list of the week, for every buyer.
    from_best_sellers = np.repeat(
        np.arange(len(buyers)), len(about.best_sellers)
    ) * how_many + np.tile(about.best_sellers, len(buyers))
    best_seller_place = np.zeros(how_many, dtype=np.int64)
    best_seller_place[about.best_sellers] = np.arange(1, len(about.best_sellers) + 1)

    # Every product once for a customer, whichever sources brought it.
    candidate = np.unique(np.concatenate((from_own, from_together, from_best_sellers)))
    of_customer, of_product = candidate // how_many, candidate % how_many

    # Stage 2: what is known about each candidate.
    is_own, own_row = found_in(own_pair, candidate)
    is_linked, linked_row = found_in(together_pair, candidate)
    is_together, together_row = found_in(from_together, candidate)

    def of_own(values: np.ndarray, otherwise: float) -> np.ndarray:
        return np.where(is_own, values[own_row] if len(values) else 0, otherwise)

    def of_linked(values: np.ndarray) -> np.ndarray:
        return np.where(is_linked, values[linked_row] if len(values) else 0, 0)

    def pieces_of_the_same(kind: np.ndarray) -> np.ndarray:
        """The pieces the customer bought of other products of the same kind."""
        kinds = int(kind.max()) + 1 if len(kind) else 1
        pair_of_kind, pieces = added_up(own_customer * kinds + kind[own_product], own_pieces)
        has_some, row = found_in(pair_of_kind, of_customer * kinds + kind[of_product])
        of_the_kind = np.where(has_some, pieces[row] if len(pieces) else 0, 0)
        return of_the_kind - of_own(own_pieces, 0)

    buyers_13 = about.buyers_last_13_weeks[of_product]
    has_bought = customer_products[of_customer] > 0
    columns = {
        "own_pieces": of_own(own_pieces, 0),
        "own_days": of_own(own_days, 0),
        "days_since_own_purchase": of_own(cut_off - own_last_day, EMPTY),
        "own_place": of_own(own_place, EMPTY),
        "together_times": of_linked(together_times),
        "together_links": of_linked(together_links),
        "together_place": np.where(
            is_together, together_place[together_row] if len(together_place) else 0, EMPTY
        ),
        "pieces_last_week": about.pieces_last_week[of_product],
        "pieces_last_4_weeks": about.pieces_last_4_weeks[of_product],
        "pieces_last_13_weeks": about.pieces_last_13_weeks[of_product],
        "buyers_last_4_weeks": about.buyers_last_4_weeks[of_product],
        "buyers_last_13_weeks": buyers_13,
        "bought_again_per_1000": np.where(
            buyers_13 > 0,
            1000 * about.buyers_again_last_13_weeks[of_product] // np.maximum(buyers_13, 1),
            EMPTY,
        ),
        "best_seller_place": np.where(
            best_seller_place[of_product] > 0, best_seller_place[of_product], EMPTY
        ),
        "days_on_sale": cut_off - about.first_day[of_product],
        "customer_products": customer_products[of_customer],
        "customer_pieces": customer_pieces[of_customer],
        "customer_days": customer_days[of_customer],
        "customer_days_since_last_purchase": np.where(
            has_bought, cut_off - customer_last_day[of_customer], EMPTY
        ),
        "own_pieces_same_design": pieces_of_the_same(products.design),
        "own_pieces_same_type": pieces_of_the_same(products.kind),
        "own_pieces_same_department": pieces_of_the_same(products.department),
    }
    if tuple(columns) != INPUT_NAMES:
        raise ValueError("The inputs are not the ones that the list of inputs names.")
    inputs = np.column_stack([columns[name] for name in INPUT_NAMES]).astype(np.float32)
    if len(candidate) and (inputs[:, INPUT_NAMES.index("days_on_sale")] < 1).any():
        raise ValueError("A candidate was first sold on or after the cut-off date.")
    return Candidates(
        buyers=buyers,
        customer=of_customer,
        product=of_product,
        inputs=inputs,
        from_own=found_in(from_own, candidate)[0],
        from_together=is_together,
        from_best_sellers=best_seller_place[of_product] > 0,
    )


# ----------------------------------------------------------------------------------------
# Stage 3: the filter
# ----------------------------------------------------------------------------------------


def still_on_sale(candidates: Candidates) -> Candidates:
    """Drop every product that sold no piece in the four weeks before the week."""
    sold = candidates.inputs[:, INPUT_NAMES.index("pieces_last_4_weeks")] > 0
    return candidates.only(sold)


# ----------------------------------------------------------------------------------------
# Stage 4: the model
# ----------------------------------------------------------------------------------------


def was_bought(
    purchases: Purchases, products: Products, cut_off: int, candidates: Candidates
) -> np.ndarray:
    """For each candidate: did the customer buy the product in the seven days of the week?

    This is the only function that reads the week itself. The model learns from its answer,
    so the job calls it for the weeks to learn from and never for a week of the lists.
    """
    rows = purchases.between(cut_off, cut_off + 7)
    is_buyer, place = found_in(candidates.buyers, purchases.customer[rows])
    bought = np.unique(place[is_buyer] * len(products) + purchases.product[rows][is_buyer])
    return found_in(bought, candidates.customer * len(products) + candidates.product)[0]


def drawn_number(week: int, customer_keys: np.ndarray, article_ids: np.ndarray) -> np.ndarray:
    """A whole number for each candidate that looks drawn by chance and never changes.

    It mixes the week, the customer number and the product number so thoroughly that the
    result says nothing about any of them (the last steps are known as "splitmix64"). The
    same candidate gets the same number on every run and on every machine.
    """
    mask = 0xFFFFFFFFFFFFFFFF
    with np.errstate(over="ignore"):
        mixed = (
            np.uint64((week * 0x9E3779B97F4A7C15) & mask)
            + customer_keys.astype(np.uint64) * np.uint64(0xBF58476D1CE4E5B9)
            + article_ids.astype(np.uint64) * np.uint64(0x94D049BB133111EB)
        )
        mixed ^= mixed >> np.uint64(30)
        mixed *= np.uint64(0xBF58476D1CE4E5B9)
        mixed ^= mixed >> np.uint64(27)
        mixed *= np.uint64(0x94D049BB133111EB)
        mixed ^= mixed >> np.uint64(31)
    return mixed


def to_learn_from(
    week: int, candidates: Candidates, products: Products, bought: np.ndarray
) -> np.ndarray:
    """Which candidates the model learns from: every one that was bought, one in ten others."""
    drawn = drawn_number(
        week, candidates.buyers[candidates.customer], products.article_ids[candidates.product]
    )
    return bought | (drawn % np.uint64(ONE_IN) == 0)


def train(inputs: np.ndarray, bought: np.ndarray) -> lightgbm.Booster:
    """Let the model learn which candidates are bought. The same model on every run."""
    settings = {
        "objective": "binary",
        "learning_rate": LEARNING_RATE,
        "num_leaves": LEAVES,
        "min_data_in_leaf": SMALLEST_LEAF,
        "bagging_fraction": SHARE_OF_ROWS,
        "bagging_freq": 1,
        "feature_fraction": SHARE_OF_INPUTS,
        "seed": SEED,
        "deterministic": True,
        "force_col_wise": True,
        "num_threads": THREADS,
        "verbosity": -1,
    }
    rows = lightgbm.Dataset(
        np.ascontiguousarray(inputs, dtype=np.float32),
        label=bought.astype(np.float32),
        feature_name=list(INPUT_NAMES),
        free_raw_data=True,
    )
    return lightgbm.train(settings, rows, num_boost_round=TREES)


def chances(model: lightgbm.Booster, candidates: Candidates) -> np.ndarray:
    """The chance of being bought that the model gives each candidate, in billionths.

    A whole number, so that two candidates are level only if they are level to the ninth
    digit, on any machine.
    """
    if len(candidates) == 0:
        return np.zeros(0, dtype=np.int64)
    chance = model.predict(np.ascontiguousarray(candidates.inputs), num_threads=THREADS)
    return np.rint(chance * 1_000_000_000).astype(np.int64)


# ----------------------------------------------------------------------------------------
# Stage 5: the selector
# ----------------------------------------------------------------------------------------

# A place of a list that holds no product.
NO_PRODUCT = -1


def the_lists(candidates: Candidates, score: np.ndarray, products: Products) -> np.ndarray:
    """For each buyer the twelve candidates with the highest score, as product numbers.

    One row per buyer, in the order of the buyers, and one column per place. Among
    candidates that are level, the lower product number comes first. A list with fewer than
    twelve candidates is filled up with NO_PRODUCT.
    """
    lists = np.full((len(candidates.buyers), LIST_PLACES), NO_PRODUCT, dtype=np.int64)
    order = np.lexsort((candidates.product, -score, candidates.customer))
    customer = candidates.customer[order]
    place = place_in_group(customer)
    on_the_list = place <= LIST_PLACES
    lists[customer[on_the_list], place[on_the_list] - 1] = products.article_ids[
        candidates.product[order][on_the_list]
    ]
    return lists
