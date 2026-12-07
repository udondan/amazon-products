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

# Product page
PRODUCT_TITLE = "#productTitle"
PRODUCT_BYLINE = ["#bylineInfo", "#visitStoreDesktopUrl"]
PRODUCT_BREADCRUMBS = "#wayfinding-breadcrumbs_feature_div li a"
PRODUCT_PRICE_BLOCK = "#corePriceDisplay_desktop_feature_div"
#: The price to pay, whose ``.a-offscreen`` is empty: its visible parts (symbol, whole and fraction) make the price.
PRODUCT_PRICE = "#corePriceDisplay_desktop_feature_div .priceToPay [aria-hidden='true']"
PRODUCT_PRICE_FALLBACK = (
    "#corePrice_feature_div .a-price .a-offscreen, #corePrice_desktop .apexPriceToPay .a-offscreen"
)
PRODUCT_LIST_PRICE = "#corePriceDisplay_desktop_feature_div .basisPrice"
PRODUCT_LIST_PRICE_LABEL = ".apex-basisprice-label"
PRODUCT_SAVINGS = "#corePriceDisplay_desktop_feature_div .savingsPercentage"
PRODUCT_UNIT_PRICE = "#corePriceDisplay_desktop_feature_div .pricePerUnit"
PRODUCT_COUPON = ".couponLabelText"
PRODUCT_DEAL = "#dealBadgeSupportingText"
PRODUCT_PROMOTIONS = "#promoPriceBlockMessage_feature_div [id^='promoMessage']"
PRODUCT_AVAILABILITY = "#availability"
PRODUCT_DELIVERY = "#mir-layout-DELIVERY_BLOCK-slot-PRIMARY_DELIVERY_MESSAGE_LARGE"
PRODUCT_FASTEST_DELIVERY = "#mir-layout-DELIVERY_BLOCK-slot-SECONDARY_DELIVERY_MESSAGE_LARGE"
PRODUCT_SELLER = "#merchantInfoFeature_feature_div"
PRODUCT_SHIPS_FROM = "#fulfillerInfoFeature_feature_div"
PRODUCT_OFFER_LABEL = ".offer-display-feature-label"
PRODUCT_OFFER_TEXT = ".offer-display-feature-text-message"
PRODUCT_SELLER_LINK = "#sellerProfileTriggerId"
PRODUCT_OTHER_OFFERS = "#aod-ingress-link, #olpLinkWidget_feature_div a"
PRODUCT_RATING = "#acrPopover .a-icon-alt"
PRODUCT_RATING_COUNT = "#acrCustomerReviewText"
PRODUCT_HISTOGRAM_ROW = "#histogramTable li"
#: The label of a row of the histogram: the link of the stars, or the hidden text if there are no ratings to link.
PRODUCT_HISTOGRAM_LABEL = "a[aria-label], .a-offscreen"
PRODUCT_BOUGHT_PAST_MONTH = "#social-proofing-faceout-title-tk_bought"
PRODUCT_BADGES = ["#acBadge_feature_div .mvt-ac-badge-rectangle"]
PRODUCT_FEATURES = "#feature-bullets li .a-list-item"
PRODUCT_DESCRIPTION = "#productDescription"
#: The tables of technical details and product information
PRODUCT_DETAIL_ROWS = "#prodDetails tr, #productOverview_feature_div tr"
PRODUCT_DETAIL_BULLETS = "#detailBullets_feature_div li"
PRODUCT_DETAIL_BULLET_NAME = ".a-text-bold"
PRODUCT_BEST_SELLERS_RANK = "li"
PRODUCT_VARIATIONS = "[id^='inline-twister-row-']"
PRODUCT_VARIATIONS_ID_PREFIX = "inline-twister-row-"
PRODUCT_VARIATION_TITLE = "[id^='inline-twister-dim-title-']"
PRODUCT_VARIATION_OPTION = "li[data-asin]"
PRODUCT_VARIATION_OPTION_IMAGE = "img[alt]"
PRODUCT_MAIN_IMAGE = "#landingImage"
PRODUCT_IMAGES = "#altImages img"
PRODUCT_REVIEW = "[data-hook='review'][id]"
PRODUCT_REVIEW_AUTHOR = ".a-profile-name"
PRODUCT_REVIEW_RATING = (
    "[data-hook='review-star-rating'] .a-icon-alt, [data-hook='cmps-review-star-rating'] .a-icon-alt"
)
PRODUCT_REVIEW_TITLE = "[data-hook='reviewTitle'], [data-hook='review-title']"
PRODUCT_REVIEW_DATE = "[data-hook='review-date']"
PRODUCT_REVIEW_VARIANT = "[data-hook='format-strip']"
PRODUCT_REVIEW_VERIFIED = "[data-hook='avp-badge']"
PRODUCT_REVIEW_TEXT = "[data-hook='reviewRichContentContainer'], [data-hook='review-body']"
PRODUCT_REVIEW_HELPFUL = "[data-hook='helpful-vote-statement']"
