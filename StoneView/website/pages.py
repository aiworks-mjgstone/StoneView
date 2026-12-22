"""Wording and search-engine details of the information pages (Stone Products, About Us, FAQ's).

These pages stand at the addresses the previous mjgstone.com.au used, with the wording Google
indexed there, so the site keeps its place in the search results.
"""

from django.conf import settings

# Asked-and-answered, in the order of the page. Also given to search engines as FAQPage data.
FAQ_GROUPS = [
    {
        "title": "Quartz bench tops",
        "questions": [
            {
                "question": "Can quartz bench tops be used outside?",
                "answer": "In general this use is not recommended, and manufacturers will not cover stone used "
                          "outdoors under their warranty. Please call us though, as there are some new products "
                          "being released to the market which can be used outdoors.",
            },
            {
                "question": "Can I cut on my quartz bench top?",
                "answer": "Most engineered stones are at least 94% quartz and will endure the toughest treatment. "
                          "However, it is always recommended that you use a cutting board.",
            },
            {
                "question": "Do I need to seal a quartz bench top?",
                "answer": "No. Quartz surfaces are virtually non-porous, and you will never have to use a sealer. "
                          "They are not indestructible, however, and care should still be taken to avoid etching.",
            },
        ],
    },
    {
        "title": "Natural stone bench tops",
        "questions": [
            {
                "question": "What is marble?",
                "answer": "Marble is a metamorphic rock resulting from the re-crystallisation of limestone. "
                          "Commercially, however, all calcareous rocks produced by nature and capable of taking "
                          "a polish are called marbles.",
            },
            {
                "question": "What is granite?",
                "answer": "Granite is an igneous rock of visible crystalline formation and texture.",
            },
            {
                "question": "Does natural stone need sealing?",
                "answer": "Yes. All natural stone is porous and will require a specialised stone sealer to combat "
                          "staining. MJG Stone can organise this through a trusted sealing company offering a "
                          "10 year limited warranty, and the cost of sealing is minimal. In the past, customers "
                          "have been turned off using a natural stone for their benchtops for fear of staining. "
                          "This is not the case any more: with the range of new age sealers available, customers "
                          "can rest assured of an easily cleanable and usable benchtop.",
            },
            {
                "question": "What is the difference between marble and granite?",
                "answer": "In relation to the usability of both in a household environment, granite will generally "
                          "be stronger and less susceptible to scratching, staining and etching. Granite is in "
                          "most cases the preferred choice for kitchen benchtops due to its stronger "
                          "characteristics. However, marble can be sealed to prevent staining and etching, and "
                          "scratches can easily be repaired compared to granite. Marble is most commonly used in "
                          "bathroom benchtops and in wall and floor applications. Visibly, marble can be "
                          "characterised by its natural soft appearance; granite in most cases has a more "
                          "distinct, sharp definition to its patterns.",
            },
        ],
    },
]

# The stone brands the old Quartz & Natural Stone Bench Tops page sent visitors to
STONE_BRANDS = [
    ("Caesarstone", "https://www.caesarstone.com.au/"),
    ("Smartstone", "https://www.smartstone.com.au/"),
    ("Silestone", "https://www.silestoneoceania.com/"),
    ("Stone Ambassador", "https://www.stoneambassador.com.au/"),
    ("Quantum Quartz", "https://www.wk.com.au/"),
    ("YDL Stone", "https://www.ydlstone.com.au/"),
]

# The wording of the old Kitchens and Bathrooms pages, shown under the projects
GALLERY_COPY = {
    "kitchen": {
        "title": "Stone kitchen bench tops",
        "paragraphs": [
            "Stone has been used for kitchens for thousands of years. Both marble and granite have stood the "
            "test of time and have proved themselves time and time again. With the introduction of engineered "
            "stones such as Caesarstone, Silestone, Quantum Quartz, Essastone and Trend stone, we can now offer "
            "more alternatives to the natural beauty of granite and marble. Engineered stones are extremely "
            "hard wearing and do not require the maintenance of some natural stone.",
            "With design in mind, there is not much that we cannot do with stone. Your stone kitchen bench top "
            "can include mitred gables, rounded corners, carved drain boards or grooves and under-slung sinks. "
            "Your stone kitchen bench top is only limited by your imagination. If you can think it, we can "
            "probably make it.",
            "Stone kitchens really are the ultimate in design; the ability to have a cool preparation surface "
            "is handy for all the pastry chefs.",
            "Our team of master craftsmen can ensure that your dream kitchen arrives on site precisely how you "
            "ordered it.",
            "Stone kitchen bench tops will last the test of time. Whether man-made or natural stone, the "
            "products are extremely hard wearing and durable. A natural choice for your stone kitchen bench top.",
        ],
    },
    "bathroom": {
        "title": "Stone vanity tops and bathrooms",
        "paragraphs": [
            "Stone such as marble can offer a warm feel, with soft tones and eye-catching veining to enhance "
            "any vanity unit. Marble, granite and engineered stones can quite easily be turned into vanity tops "
            "and, mixed with designer bowls, can create a functional and elegant stone bench top. Stone need not "
            "be limited to the top: it can also be included as fascia panels, known as aprons, or even as "
            "splashbacks.",
            "Engineered stones such as Caesarstone or Quantum Quartz offer other design alternatives. A vast "
            "colour range allows the designer a multitude of options, from strong vibrant colours to clean, "
            "sleek tones for a more modern feel.",
        ],
    },
}

# Old addresses that have no page of their own any more, and where each now leads. Search engines
# and old links are sent on permanently, so the old page's standing passes to the new one.
# Checked in order; each is a regular expression matched against the address without its first slash.
OLD_ADDRESSES = [
    (r"^contact(/.*)?$", "/#contact"),
    (r"^about-us/.+$", "/about-us/"),
    (r"^(products/.+|quartz-and-natural-stone-bench-tops|engineered-stone-and-natural-granite-bench-tops"
     r"|silestone-bacterial-resistant-engineered-stone|floors|glass-splashbacks|printed-glass-splashbacks"
     r"|stone|stone-furniture)(/.*)?$", "/products/"),
    (r"^(faq-s/.+|faq-items(/.*)?|faq_category(/.*)?|faq|faqs)/?$", "/faq-s/"),
    (r"^(blog|category)(/.*)?$", "/faq-s/"),
    (r"^(a-brief-guide-to-stone-sealing|historic-marble-to-remain-on-act-supreme-court-building"
     r"|two-reasons-why-marble-is-right-for-you|why-it-matters-which-marble-and-stone-supplier-you-choose"
     r"|why-selecting-marble-or-stone)(/.*)?$", "/faq-s/"),
    (r"^kitchens/.+$", "/kitchens/"),
    (r"^bathrooms/.+$", "/bathrooms/"),
    (r"^gallery(/.*)?$", "/kitchens/"),
    (r"^(home-2|slide-page|shop|testimonials|terms-and-conditions)(/.*)?$", "/"),
]

# The pages search engines are invited to list, most important first
SITEMAP_PATHS = ["/", "/products/", "/kitchens/", "/bathrooms/", "/about-us/", "/faq-s/"]


def absolute(path):
    """The address of a page as search engines should know it."""
    return settings.SITE_URL + path
