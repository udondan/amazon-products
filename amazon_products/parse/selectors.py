"""The CSS selectors of all pages, so a change of Amazon's markup only needs a change here."""

# Pages that are not the requested one
CAPTCHA = ["form[action*='validateCaptcha']", "#captchacharacters", "img[src*='/captcha/']"]
SIGN_IN = ["form[name='signIn']", "#ap_email", "#ap_password", "#auth-mfa-otpcode"]

# Search results page
SEARCH_MAIN_SLOT = ".s-main-slot"
SEARCH_RESULT = "[data-component-type='s-search-result'][data-asin]"
SEARCH_RESULT_SPONSORED = ".puis-sponsored-label-text"
SEARCH_RESULT_SPONSORED_CLASS = "AdHolder"
SEARCH_RESULT_TITLE = "[data-cy='title-recipe'] a h2, [data-cy='title-recipe'] h2"
SEARCH_RESULT_TITLE_DIFFERENTIATORS = "[data-cy='title-recipe'] .title-differentiators"
SEARCH_RESULT_IMAGE = "img.s-image"
SEARCH_RESULT_PRICE = "[data-cy='price-recipe'] .a-price:not(.a-text-price) .a-offscreen"
SEARCH_RESULT_LIST_PRICE = "[data-cy='price-recipe'] .a-price[data-a-strike]"
SEARCH_RESULT_UNIT_PRICE = "[data-cy='price-recipe'] .a-price.a-text-price:not([data-a-strike])"
PRICE_TEXT = ".a-offscreen"
SEARCH_RESULT_SAVINGS = "[data-cy='price-recipe'] .s-promotion-highlight-color"
SEARCH_RESULT_REVIEWS = "[data-cy='reviews-block']"
SEARCH_RESULT_RATING = "[data-cy='reviews-block'] .a-icon-alt"
SEARCH_RESULT_RATING_COUNT = "[data-cy='reviews-block'] a[aria-label]"
SEARCH_RESULT_SECONDARY_TEXT = "[data-cy='reviews-block'] span.a-color-secondary"
SEARCH_RESULT_PRIME = "i.a-icon-prime"
SEARCH_RESULT_BADGES = [
    ".a-badge-text",
    ".rio-badge-component [role='group']",
    "[data-cy='reviews-block'] .puis-bold-weight-text",
]
SEARCH_RESULT_COUPON = ".s-coupon-unclipped"
SEARCH_RESULT_DELIVERY = "[data-cy='delivery-recipe'] .udm-primary-delivery-message"
SEARCH_RESULT_DELIVERY_RECIPE = "[data-cy='delivery-recipe']"
SEARCH_RESULT_OTHER_OFFERS = "[data-cy='secondary-offer-recipe']"
SEARCH_RESULT_INFO = "[data-component-type='s-result-info-bar'] h1"
SEARCH_NEXT_PAGE = "a.s-pagination-next"
SEARCH_CATEGORIES = "#searchDropdownBox option"
SEARCH_SORTS = "#s-result-sort-select option"

# Filters of the search results page
FILTERS = "#s-refinements"
FILTER_GROUP_TITLE = "[id$='-title']"
#: Groups without title element, e.g. the price: a container ``filter-KEY`` with a heading
FILTER_GROUP_CONTAINER = "[id^='filter-']"
FILTER_GROUP_HEADING = ".sf-refinement-heading"
FILTER_OPTION_LINK = "a.s-navigation-item"
FILTER_OPTION_CHECKED = "input[type='checkbox'][checked]"
DEPARTMENTS = "#departments"
DEPARTMENT_OPTION = "li[id^='n/']"
