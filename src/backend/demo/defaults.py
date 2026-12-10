"""Parameters that define how the demo site will be built."""

NB_OBJECTS = {
    "users": 50,
    # Demo users (the first ones) that own forms: each one gets a copy of every blueprint
    "form_owners": 3,
    # Number of responses of a form with a weight of 1 (see `weight` in `FORMS`)
    "responses_per_form": 25,
    # Collaborators added on each form, with varied roles
    "accesses_per_form": 3,
    # Pending invitations per form that has at least one access besides its owner
    "invitations_per_form": 1,
    # Age in days of the oldest forms, responses are spread over the following days
    "history_days": 30,
}

# Seed of the random generator, so that repeated runs produce the same data
RANDOM_SEED = 20261207

DEV_USERS = [
    {"email": "forms@example.org", "language": "en-us"},
]

# Emails of the pending invitations (people without an account)
INVITATION_EMAILS = [
    "alex.martin@example.org",
    "sam.rivera@example.org",
    "robin.dupont@example.org",
    "charlie.nguyen@example.org",
    "jules.bernard@example.org",
]


def options(*labels):
    """Build the config of a choice question, with ids derived from the labels."""
    return [
        {"id": label.lower().replace(" ", "-").replace("'", ""), "label": label} for label in labels
    ]


# Form blueprints. Each one is created for every form owner.
#   status: draft | published | closed | trashed
#   weight: multiplier of NB_OBJECTS["responses_per_form"]
#   age: days since the form was created (relative to "history_days")
# Questions: type, title, required, config, validation, plus generation hints:
#   samples: values drawn for text questions
#   weights: relative weight of each option (choice types), default is a decreasing skew
#   other: probability of an "Other" answer when the question allows it
FORMS = [
    {
        "key": "offsite",
        "title": "Team offsite registration",
        "description": "Tell us if you join the offsite and what you need on site.",
        "status": "published",
        "response_reach": "authenticated",
        "settings": {
            "collect_email": "verified",
            "confirmation_message": "Thanks, your registration is recorded.",
        },
        "weight": 0.6,
        "age": 28,
        "questions": [
            {
                "type": "text_block",
                "title": "Practical information",
                "description": "The offsite takes place over two days. Meals are provided.",
            },
            {
                "type": "short_text",
                "title": "Full name",
                "required": True,
                "samples": [
                    "Camille Laurent",
                    "Noa Kessler",
                    "Yasmine Haddad",
                    "Louis Fabre",
                    "Inès Moreau",
                    "Tom Becker",
                    "Léa Garnier",
                    "Malik Brandt",
                    "Sofia Petit",
                    "Hugo Marchand",
                ],
            },
            {
                "type": "single_choice",
                "title": "Will you attend?",
                "required": True,
                "config": {"options": options("Yes", "No", "Maybe")},
                "weights": [8, 1, 2],
            },
            {
                "type": "multiple_choice",
                "title": "Which days will you attend?",
                "config": {
                    "options": options("Day 1", "Day 2", "Evening dinner"),
                    "min_selected": 1,
                },
                "weights": [9, 7, 5],
            },
            {
                "type": "dropdown",
                "title": "Departure city",
                "required": True,
                "config": {"options": options("Paris", "Lyon", "Lille", "Nantes", "Toulouse")},
                "weights": [6, 3, 2, 2, 1],
            },
            {
                "type": "multiple_choice",
                "title": "Dietary requirements",
                "config": {
                    "options": options("Vegetarian", "Vegan", "Gluten free", "No pork"),
                    "allow_other": True,
                },
                "weights": [3, 1, 1, 1],
                "other": 0.1,
                "samples": ["Lactose intolerant", "Peanut allergy"],
            },
            {"type": "date", "title": "Arrival date", "date_offset": [20, 40]},
            {
                "type": "number",
                "title": "How many guests are you bringing?",
                "config": {"min": 0, "max": 4, "decimals": 0},
            },
            {
                "type": "time",
                "title": "When do you expect to arrive?",
                "config": {"min": "08:00", "max": "22:00"},
            },
            {
                "type": "long_text",
                "title": "Anything else we should know?",
                "config": {"max_length": 500},
                "samples": [
                    "I need a ground-floor room.",
                    "Arriving late on the first evening.",
                    "Happy to help with the logistics.",
                    "Travelling with a guide dog.",
                ],
            },
        ],
    },
    {
        "key": "satisfaction",
        "title": "Customer satisfaction survey",
        "description": "Help us improve the service: it takes two minutes.",
        "status": "published",
        "response_reach": "public",
        "settings": {
            "collect_email": "none",
            "confirmation_message": "Thank you for your feedback!",
            "privacy_notice": "Answers are anonymous and only used to improve the service.",
        },
        "weight": 2,
        "age": 30,
        "questions": [
            {
                "type": "linear_scale",
                "title": "How satisfied are you with the service overall?",
                "required": True,
                "config": {
                    "min": 1,
                    "max": 5,
                    "min_label": "Not satisfied",
                    "max_label": "Very satisfied",
                },
                "weights": [1, 2, 4, 9, 7],
            },
            {
                "type": "linear_scale",
                "title": "How likely are you to recommend us?",
                "required": True,
                "config": {
                    "min": 0,
                    "max": 10,
                    "min_label": "Not likely",
                    "max_label": "Very likely",
                },
                "weights": [1, 0.5, 0.5, 1, 1, 2, 2, 4, 6, 6, 4],
            },
            {
                "type": "single_choice",
                "title": "How often do you use the service?",
                "required": True,
                "config": {"options": options("Daily", "Weekly", "Monthly", "Rarely")},
                "weights": [5, 6, 3, 1],
            },
            {
                "type": "multiple_choice",
                "title": "What do you value the most?",
                "config": {
                    "options": options("Ease of use", "Support", "Price", "Reliability"),
                    "allow_other": True,
                },
                "weights": [8, 3, 2, 6],
                "other": 0.08,
                "samples": ["Open source", "Data hosted locally"],
            },
            {
                "type": "long_text",
                "title": "What could we do better?",
                "samples": [
                    "Faster exports would help a lot.",
                    "More templates to start from.",
                    "The mobile layout is a bit cramped.",
                    "Nothing to add, it works well for us.",
                    "Please add more languages.",
                    "Notifications are sometimes late.",
                ],
            },
            {
                "type": "email",
                "title": "Leave your email if you want a follow-up",
                "samples": [
                    "marie.durand@example.org",
                    "paul.lambert@example.org",
                    "nina.roche@example.org",
                    "omar.benali@example.org",
                ],
            },
        ],
    },
    {
        "key": "workshop",
        "title": "Workshop feedback",
        "description": "Share your thoughts on today's workshop.",
        "status": "published",
        "response_reach": "public",
        "settings": {
            "collect_email": "input",
            "send_respondent_copy": "opt_in",
            "allow_submit_another": False,
        },
        "weight": 0.8,
        "age": 21,
        "questions": [
            {
                "type": "dropdown",
                "title": "Which session did you attend?",
                "required": True,
                "config": {
                    "options": options("Introduction", "Hands-on lab", "Deep dive", "Closing panel")
                },
                "weights": [4, 6, 3, 2],
            },
            {
                "type": "linear_scale",
                "title": "Quality of the content",
                "required": True,
                "config": {"min": 1, "max": 5, "min_label": "Poor", "max_label": "Excellent"},
                "weights": [0.5, 1, 3, 8, 6],
            },
            {
                "type": "linear_scale",
                "title": "Pace of the session",
                "config": {"min": 1, "max": 5, "min_label": "Too slow", "max_label": "Too fast"},
                "weights": [1, 3, 8, 3, 1],
            },
            {
                "type": "rating",
                "title": "Overall rating",
                "config": {"max": 5},
                "weights": [0.5, 1, 3, 8, 6],
            },
            {
                "type": "single_choice",
                "title": "Would you join another workshop?",
                "config": {"options": options("Yes", "No", "Not sure"), "allow_other": True},
                "weights": [10, 1, 3],
                "other": 0.05,
                "samples": ["Only if it is remote"],
            },
            {
                "type": "short_text",
                "title": "One word to describe it",
                "validation": {"kind": "length", "max": 30},
                "samples": ["Useful", "Practical", "Inspiring", "Dense", "Friendly", "Clear"],
            },
            {
                "type": "long_text",
                "title": "Suggestions for next time",
                "samples": [
                    "More time for questions.",
                    "Share the slides beforehand.",
                    "A shorter break would be enough.",
                    "Loved the exercises.",
                ],
            },
        ],
    },
    {
        "key": "contact",
        "title": "Contact request",
        "description": "Write to the team and we will get back to you within a few days.",
        "status": "published",
        "response_reach": "public",
        "settings": {"collect_email": "none"},
        "weight": 0.7,
        "age": 25,
        "questions": [
            {
                "type": "short_text",
                "title": "Your name",
                "required": True,
                "validation": {"kind": "length", "min": 2, "max": 80},
                "samples": [
                    "Elise Fournier",
                    "Karim Saidi",
                    "Julia Meyer",
                    "Antoine Roux",
                    "Mia Schmitt",
                    "Pablo Ortega",
                ],
            },
            {
                "type": "email",
                "title": "Your email address",
                "required": True,
                "samples": [
                    "elise.fournier@example.org",
                    "karim.saidi@example.org",
                    "julia.meyer@example.org",
                    "antoine.roux@example.org",
                    "mia.schmitt@example.org",
                    "pablo.ortega@example.org",
                ],
            },
            {
                "type": "short_text",
                "title": "Phone number (optional)",
                "validation": {"kind": "number"},
                "samples": ["0612345678", "0498765432"],
            },
            {
                "type": "dropdown",
                "title": "Topic",
                "required": True,
                "config": {
                    "options": options("Question", "Bug report", "Partnership", "Press", "Other")
                },
                "weights": [8, 5, 2, 1, 2],
            },
            {
                "type": "long_text",
                "title": "Your message",
                "required": True,
                "validation": {"kind": "length", "min": 10},
                "samples": [
                    "Hello, is there an API to read the responses?",
                    "The export button does nothing on my browser, can you check?",
                    "We would like to discuss a collaboration with your team.",
                    "Could you tell me where the data is hosted?",
                ],
            },
        ],
    },
    {
        "key": "quiz",
        "title": "Onboarding quiz",
        "description": "Check what you remember from your first week. Work in progress.",
        "status": "draft",
        "response_reach": "authenticated",
        "settings": {"collect_email": "verified"},
        "weight": 0,
        "age": 3,
        "questions": [
            {
                "type": "text_block",
                "title": "Welcome",
                "description": "Five short questions, no score.",
            },
            {
                "type": "single_choice",
                "title": "Where do you find the team calendar?",
                "required": True,
                "config": {"options": options("In the wiki", "In the calendar app", "In the chat")},
            },
            {
                "type": "multiple_choice",
                "title": "Which tools do you use daily?",
                "config": {"options": options("Chat", "Documents", "Video calls", "Drive")},
            },
            {"type": "date", "title": "When did you start?"},
        ],
    },
    {
        "key": "meetup",
        "title": "Open source meetup (closed)",
        "description": "Registrations for the autumn meetup are now closed.",
        "status": "closed",
        "response_reach": "public",
        "settings": {
            "collect_email": "input",
            "closed_message": "Registrations are closed, see you next time!",
        },
        "weight": 1,
        "age": 30,
        "closed_days_ago": 6,
        "questions": [
            {
                "type": "short_text",
                "title": "Full name",
                "required": True,
                "samples": [
                    "Chloé Vidal",
                    "Ethan Roussel",
                    "Lina Benoit",
                    "Adam Colin",
                    "Zoé Mercier",
                ],
            },
            {
                "type": "single_choice",
                "title": "Format",
                "required": True,
                "config": {"options": options("On site", "Remote")},
                "weights": [3, 2],
            },
            {
                "type": "linear_scale",
                "title": "Your experience with open source",
                "config": {"min": 1, "max": 5, "min_label": "Beginner", "max_label": "Expert"},
                "weights": [3, 4, 5, 3, 1],
            },
            {
                "type": "long_text",
                "title": "Topics you would like to see",
                "samples": [
                    "Accessibility",
                    "Self-hosting at scale",
                    "Contributing for the first time",
                ],
            },
        ],
    },
    {
        "key": "lunch",
        "title": "Lunch poll (in trash)",
        "description": "Where should we eat on Friday?",
        "status": "trashed",
        "response_reach": "restricted",
        "settings": {"collect_email": "none"},
        "weight": 0.2,
        "age": 12,
        "questions": [
            {
                "type": "single_choice",
                "title": "Where do we go?",
                "required": True,
                "config": {"options": options("Canteen", "Pizzeria", "Food truck")},
                "weights": [3, 5, 2],
            },
            {"type": "short_text", "title": "Any allergy?", "samples": ["None", "Nuts"]},
        ],
    },
]
