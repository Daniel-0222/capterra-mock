"""
Capterra Mock - A software review/comparison platform mock.
Flask application with SQLite database, auto-seeding on first run.
"""

import os
import sqlite3
import json
import math
import random
import hashlib
from datetime import datetime, timedelta
from functools import wraps
from collections import Counter

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, jsonify, g, flash, abort
)

app = Flask(__name__)
app.secret_key = 'capterra-mock-secret-key-dev-only'
app.config['DATABASE'] = os.path.join(app.instance_path, 'capterra.db')

os.makedirs(app.instance_path, exist_ok=True)

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    """Get database connection for the current request."""
    if 'db' not in g:
        g.db = sqlite3.connect(app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def query_db(query, args=(), one=False):
    """Query helper that returns list of dicts or single dict."""
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    if one:
        return dict(rv[0]) if rv else None
    return [dict(row) for row in rv]


def execute_db(query, args=()):
    """Execute a write query and commit."""
    db = get_db()
    cur = db.execute(query, args)
    db.commit()
    return cur.lastrowid


# ---------------------------------------------------------------------------
# Database initialization and seeding
# ---------------------------------------------------------------------------

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    slug TEXT NOT NULL UNIQUE,
    description TEXT,
    icon TEXT,
    product_count INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT,
    company TEXT,
    role TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    avatar_url TEXT
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    vendor TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    description TEXT,
    short_description TEXT,
    category_id INTEGER NOT NULL,
    overall_rating REAL DEFAULT 0.0,
    num_reviews INTEGER DEFAULT 0,
    pricing_model TEXT CHECK(pricing_model IN ('free','freemium','subscription','one-time')) DEFAULT 'subscription',
    starting_price REAL,
    has_free_trial INTEGER DEFAULT 0,
    deployment TEXT CHECK(deployment IN ('cloud','on-premise','both')) DEFAULT 'cloud',
    year_founded INTEGER,
    company_size TEXT,
    website_url TEXT,
    logo_url TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (category_id) REFERENCES categories(id)
);

CREATE TABLE IF NOT EXISTS product_features (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    feature_name TEXT NOT NULL,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS product_screenshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    url TEXT NOT NULL,
    caption TEXT,
    sort_order INTEGER DEFAULT 0,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
    title TEXT NOT NULL,
    body TEXT,
    pros TEXT,
    cons TEXT,
    recommend INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now')),
    helpful_count INTEGER DEFAULT 0,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_products_slug ON products(slug);
CREATE INDEX IF NOT EXISTS idx_reviews_product ON reviews(product_id);
CREATE INDEX IF NOT EXISTS idx_reviews_user ON reviews(user_id);
CREATE INDEX IF NOT EXISTS idx_products_rating ON products(overall_rating DESC);
CREATE INDEX IF NOT EXISTS idx_products_name ON products(name);
"""


def slugify(text):
    """Create a URL-friendly slug from text."""
    import re
    text = text.lower().strip()
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'[\s_]+', '-', text)
    text = re.sub(r'-+', '-', text)
    return text


def hash_password(password):
    """Simple password hashing for the mock."""
    return hashlib.sha256(password.encode()).hexdigest()


def init_db():
    """Initialize database schema."""
    db = sqlite3.connect(app.config['DATABASE'])
    db.executescript(SCHEMA_SQL)
    db.close()


def seed_database():
    """Seed the database with realistic data."""
    db = sqlite3.connect(app.config['DATABASE'])
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")

    # Check if already seeded
    count = db.execute("SELECT COUNT(*) as c FROM categories").fetchone()[0]
    if count > 0:
        db.close()
        return

    # --- Categories ---
    categories = [
        ("Project Management", "project-management", "Tools to plan, execute, and track projects", "fa-tasks"),
        ("CRM", "crm", "Customer relationship management software", "fa-users"),
        ("Accounting", "accounting", "Financial management and bookkeeping tools", "fa-calculator"),
        ("HR", "hr", "Human resources management software", "fa-id-badge"),
        ("Marketing Automation", "marketing-automation", "Automate marketing campaigns and workflows", "fa-bullhorn"),
        ("Help Desk", "help-desk", "Customer support and ticketing systems", "fa-headset"),
        ("ERP", "erp", "Enterprise resource planning solutions", "fa-building"),
        ("eCommerce", "ecommerce", "Online store and marketplace platforms", "fa-shopping-cart"),
        ("Email Marketing", "email-marketing", "Email campaign management tools", "fa-envelope"),
        ("Video Conferencing", "video-conferencing", "Video meeting and webinar platforms", "fa-video"),
        ("Document Management", "document-management", "Document storage and collaboration tools", "fa-file-alt"),
        ("Inventory Management", "inventory-management", "Stock and supply chain management", "fa-boxes"),
        ("Learning Management", "learning-management", "LMS and training platforms", "fa-graduation-cap"),
        ("Appointment Scheduling", "appointment-scheduling", "Booking and scheduling software", "fa-calendar-check"),
        ("Graphic Design", "graphic-design", "Design and creative tools", "fa-paint-brush"),
    ]

    for name, slug, desc, icon in categories:
        db.execute(
            "INSERT INTO categories (name, slug, description, icon) VALUES (?, ?, ?, ?)",
            (name, slug, desc, icon)
        )

    # --- Users ---
    users_data = [
        ("john_smith", "john@example.com", "password123", "John Smith", "Acme Corp", "Project Manager"),
        ("sarah_jones", "sarah@example.com", "password123", "Sarah Jones", "TechStart Inc", "CTO"),
        ("mike_wilson", "mike@example.com", "password123", "Mike Wilson", "DataFlow LLC", "Developer"),
        ("emily_chen", "emily@example.com", "password123", "Emily Chen", "GrowthCo", "Marketing Director"),
        ("david_brown", "david@example.com", "password123", "David Brown", "FinServ Group", "CFO"),
        ("lisa_garcia", "lisa@example.com", "password123", "Lisa Garcia", "EduTech", "HR Manager"),
        ("alex_taylor", "alex@example.com", "password123", "Alex Taylor", "RetailMax", "Operations Lead"),
        ("rachel_kim", "rachel@example.com", "password123", "Rachel Kim", "DesignHub", "Creative Director"),
        ("tom_anderson", "tom@example.com", "password123", "Tom Anderson", "HealthPlus", "IT Director"),
        ("jessica_martinez", "jessica@example.com", "password123", "Jessica Martinez", "ConsultPro", "Consultant"),
        ("chris_lee", "chris@example.com", "password123", "Chris Lee", "AutoMate Inc", "Sales Manager"),
        ("amanda_white", "amanda@example.com", "password123", "Amanda White", "CloudFirst", "Product Manager"),
        ("brian_hall", "brian@example.com", "password123", "Brian Hall", "SecureNet", "Security Analyst"),
        ("nicole_davis", "nicole@example.com", "password123", "Nicole Davis", "MediaWorks", "Content Manager"),
        ("kevin_thomas", "kevin@example.com", "password123", "Kevin Thomas", "BuildRight", "Engineering Lead"),
    ]

    for username, email, password, display_name, company, role in users_data:
        db.execute(
            "INSERT INTO users (username, email, password_hash, display_name, company, role) VALUES (?, ?, ?, ?, ?, ?)",
            (username, email, hash_password(password), display_name, company, role)
        )

    # --- Products ---
    # Each tuple: (name, vendor, category_slug, short_desc, pricing_model, starting_price, has_free_trial, deployment, year_founded)
    products_data = [
        # Project Management (category 1)
        ("Asana", "Asana Inc", "project-management", "Work management platform for teams to organize, track, and manage work", "freemium", 10.99, 1, "cloud", 2008),
        ("Monday.com", "Monday.com Ltd", "project-management", "Visual project management tool with customizable workflows", "subscription", 8.00, 1, "cloud", 2012),
        ("Trello", "Atlassian", "project-management", "Kanban-style boards for simple project tracking", "freemium", 5.00, 1, "cloud", 2011),
        ("Jira", "Atlassian", "project-management", "Agile project management for software development teams", "freemium", 7.75, 1, "both", 2002),
        ("Basecamp", "Basecamp LLC", "project-management", "All-in-one project management and team communication", "subscription", 99.00, 1, "cloud", 2004),
        ("Wrike", "Citrix", "project-management", "Versatile project management with real-time collaboration", "freemium", 9.80, 1, "cloud", 2006),
        ("ClickUp", "ClickUp Inc", "project-management", "All-in-one productivity platform with customizable views", "freemium", 7.00, 1, "cloud", 2017),
        ("Smartsheet", "Smartsheet Inc", "project-management", "Spreadsheet-like project management with automation", "subscription", 14.00, 1, "cloud", 2005),
        ("TeamFlow Pro", "TeamFlow Systems", "project-management", "Enterprise project management with resource planning", "subscription", 19.99, 1, "both", 2015),
        ("ProjectNinja", "NinjaSoft", "project-management", "Lightweight project tracking for small teams", "freemium", 4.99, 1, "cloud", 2019),

        # CRM (category 2)
        ("Salesforce", "Salesforce Inc", "crm", "World's leading CRM platform for sales and service", "subscription", 25.00, 1, "cloud", 1999),
        ("HubSpot CRM", "HubSpot Inc", "crm", "Free CRM with marketing, sales, and service hubs", "freemium", 0.00, 1, "cloud", 2006),
        ("Zoho CRM", "Zoho Corp", "crm", "Comprehensive CRM for businesses of all sizes", "freemium", 14.00, 1, "cloud", 2005),
        ("Pipedrive", "Pipedrive Inc", "crm", "Sales-focused CRM designed by salespeople", "subscription", 12.50, 1, "cloud", 2010),
        ("Freshsales", "Freshworks", "crm", "AI-powered CRM for high-velocity sales teams", "freemium", 15.00, 1, "cloud", 2016),
        ("Microsoft Dynamics 365", "Microsoft", "crm", "Enterprise CRM and ERP cloud solution", "subscription", 65.00, 1, "both", 2016),
        ("Close CRM", "Close Inc", "crm", "Inside sales CRM with built-in calling and email", "subscription", 29.00, 1, "cloud", 2013),
        ("DealBoard", "DealBoard Inc", "crm", "Visual pipeline management for growing sales teams", "subscription", 18.00, 1, "cloud", 2018),

        # Accounting (category 3)
        ("QuickBooks Online", "Intuit", "accounting", "Small business accounting and bookkeeping software", "subscription", 30.00, 1, "cloud", 1983),
        ("Xero", "Xero Ltd", "accounting", "Cloud accounting for small to medium businesses", "subscription", 13.00, 1, "cloud", 2006),
        ("FreshBooks", "FreshBooks", "accounting", "Invoicing and accounting for freelancers and small businesses", "subscription", 17.00, 1, "cloud", 2003),
        ("Wave", "Wave Financial", "accounting", "Free accounting and invoicing for small businesses", "free", 0.00, 0, "cloud", 2009),
        ("Sage Business Cloud", "Sage Group", "accounting", "Accounting and financial management for SMBs", "subscription", 25.00, 1, "both", 1981),
        ("NetSuite", "Oracle", "accounting", "Cloud ERP with advanced financial management", "subscription", 99.00, 1, "cloud", 1998),
        ("ZipBooks", "ZipBooks Inc", "accounting", "Smart accounting with automated bookkeeping features", "freemium", 15.00, 1, "cloud", 2015),
        ("LedgerPro", "LedgerPro Systems", "accounting", "Enterprise-grade accounting with multi-currency support", "subscription", 45.00, 1, "both", 2012),

        # HR (category 4)
        ("BambooHR", "BambooHR LLC", "hr", "All-in-one HR software for small and medium businesses", "subscription", 8.00, 1, "cloud", 2008),
        ("Workday", "Workday Inc", "hr", "Enterprise cloud HR and financial management", "subscription", 100.00, 1, "cloud", 2005),
        ("Gusto", "Gusto Inc", "hr", "Payroll, benefits, and HR for small businesses", "subscription", 40.00, 0, "cloud", 2011),
        ("Namely", "Namely Inc", "hr", "Mid-market HR platform with payroll and benefits", "subscription", 12.00, 1, "cloud", 2012),
        ("ADP Workforce Now", "ADP", "hr", "Comprehensive HR suite for midsized businesses", "subscription", 59.00, 1, "both", 1949),
        ("Rippling", "Rippling Inc", "hr", "Employee management combining HR, IT, and finance", "subscription", 8.00, 1, "cloud", 2016),
        ("PeopleForce", "PeopleForce Ltd", "hr", "Modern HR platform with recruitment and performance tools", "subscription", 22.00, 1, "cloud", 2018),

        # Marketing Automation (category 5)
        ("HubSpot Marketing Hub", "HubSpot Inc", "marketing-automation", "Inbound marketing platform with CRM integration", "freemium", 45.00, 1, "cloud", 2006),
        ("Marketo", "Adobe", "marketing-automation", "Enterprise marketing automation and engagement platform", "subscription", 895.00, 0, "cloud", 2006),
        ("Mailchimp", "Intuit", "marketing-automation", "Email marketing and automation for growing businesses", "freemium", 13.00, 1, "cloud", 2001),
        ("ActiveCampaign", "ActiveCampaign Inc", "marketing-automation", "Email marketing, automation, and CRM platform", "subscription", 29.00, 1, "cloud", 2003),
        ("Pardot", "Salesforce", "marketing-automation", "B2B marketing automation powered by Salesforce", "subscription", 1250.00, 0, "cloud", 2007),
        ("Drip", "Drip Inc", "marketing-automation", "Ecommerce marketing automation platform", "subscription", 39.00, 1, "cloud", 2013),
        ("GrowthEngine", "GrowthEngine Corp", "marketing-automation", "AI-driven marketing automation for SMBs", "subscription", 59.00, 1, "cloud", 2019),

        # Help Desk (category 6)
        ("Zendesk", "Zendesk Inc", "help-desk", "Customer service and engagement platform", "subscription", 19.00, 1, "cloud", 2007),
        ("Freshdesk", "Freshworks", "help-desk", "Omnichannel customer support software", "freemium", 15.00, 1, "cloud", 2010),
        ("Intercom", "Intercom Inc", "help-desk", "Conversational customer engagement platform", "subscription", 74.00, 1, "cloud", 2011),
        ("Help Scout", "Help Scout", "help-desk", "Simple helpdesk for growing companies", "subscription", 20.00, 1, "cloud", 2011),
        ("Zoho Desk", "Zoho Corp", "help-desk", "Context-aware help desk software", "freemium", 14.00, 1, "cloud", 2016),
        ("ServiceNow", "ServiceNow Inc", "help-desk", "Enterprise IT service management platform", "subscription", 100.00, 1, "both", 2003),
        ("TicketMaster Pro", "SupportWare", "help-desk", "Streamlined ticket management for support teams", "subscription", 12.00, 1, "cloud", 2017),

        # ERP (category 7)
        ("SAP S/4HANA", "SAP SE", "erp", "Next-generation enterprise resource planning suite", "subscription", 3500.00, 0, "both", 1972),
        ("Oracle ERP Cloud", "Oracle", "erp", "Complete cloud ERP for enterprise businesses", "subscription", 600.00, 0, "cloud", 1977),
        ("Microsoft Dynamics 365 Business Central", "Microsoft", "erp", "ERP for small and mid-size businesses", "subscription", 70.00, 1, "both", 2018),
        ("Odoo", "Odoo SA", "erp", "Open-source modular ERP and business applications", "freemium", 24.00, 1, "both", 2005),
        ("Acumatica", "Acumatica Inc", "erp", "Cloud ERP with flexible deployment options", "subscription", 1000.00, 1, "both", 2008),
        ("ERPNext", "Frappe Technologies", "erp", "Open-source ERP for manufacturing and distribution", "free", 0.00, 1, "both", 2008),
        ("Infor CloudSuite", "Infor", "erp", "Industry-specific cloud ERP solutions", "subscription", 500.00, 0, "cloud", 2002),

        # eCommerce (category 8)
        ("Shopify", "Shopify Inc", "ecommerce", "Complete commerce platform for online and retail stores", "subscription", 39.00, 1, "cloud", 2006),
        ("WooCommerce", "Automattic", "ecommerce", "Open-source ecommerce plugin for WordPress", "free", 0.00, 0, "both", 2011),
        ("BigCommerce", "BigCommerce Inc", "ecommerce", "Scalable ecommerce platform for growing businesses", "subscription", 39.00, 1, "cloud", 2009),
        ("Magento", "Adobe", "ecommerce", "Flexible ecommerce platform for enterprise", "freemium", 0.00, 0, "both", 2008),
        ("Squarespace", "Squarespace Inc", "ecommerce", "All-in-one website builder with online store", "subscription", 33.00, 1, "cloud", 2003),
        ("Wix eCommerce", "Wix.com", "ecommerce", "Website builder with integrated online store", "subscription", 27.00, 0, "cloud", 2006),
        ("CartBlaze", "CartBlaze Ltd", "ecommerce", "High-performance ecommerce for mid-market brands", "subscription", 79.00, 1, "cloud", 2016),

        # Email Marketing (category 9)
        ("Mailchimp", "Intuit", "email-marketing", "All-in-one email marketing and automation platform", "freemium", 13.00, 1, "cloud", 2001),
        ("Constant Contact", "Constant Contact", "email-marketing", "Email marketing with event management tools", "subscription", 12.00, 1, "cloud", 1995),
        ("SendGrid", "Twilio", "email-marketing", "Email delivery and marketing campaigns at scale", "freemium", 19.95, 1, "cloud", 2009),
        ("ConvertKit", "ConvertKit Inc", "email-marketing", "Email marketing for creators and bloggers", "freemium", 9.00, 1, "cloud", 2013),
        ("Campaign Monitor", "Campaign Monitor", "email-marketing", "Beautiful email campaigns made simple", "subscription", 9.00, 0, "cloud", 2004),
        ("GetResponse", "GetResponse", "email-marketing", "Email marketing with landing pages and webinars", "subscription", 15.58, 1, "cloud", 1998),
        ("MailerLite", "MailerLite", "email-marketing", "Simple email marketing for small businesses", "freemium", 10.00, 1, "cloud", 2010),

        # Video Conferencing (category 10)
        ("Zoom", "Zoom Video Communications", "video-conferencing", "Video meetings, webinars, and team chat", "freemium", 13.33, 1, "cloud", 2011),
        ("Microsoft Teams", "Microsoft", "video-conferencing", "Team collaboration with video conferencing", "freemium", 4.00, 1, "both", 2017),
        ("Google Meet", "Google", "video-conferencing", "Secure video meetings for everyone", "freemium", 6.00, 1, "cloud", 2017),
        ("Webex", "Cisco", "video-conferencing", "Enterprise video conferencing and collaboration", "freemium", 13.50, 1, "both", 1995),
        ("GoTo Meeting", "GoTo", "video-conferencing", "Simple and reliable online meetings", "subscription", 12.00, 1, "cloud", 2004),
        ("BlueJeans", "Verizon", "video-conferencing", "Interoperable video conferencing platform", "subscription", 12.49, 1, "cloud", 2009),
        ("RingCentral Video", "RingCentral", "video-conferencing", "Video meetings with team messaging and phone", "freemium", 20.00, 1, "cloud", 1999),

        # Document Management (category 11)
        ("Google Workspace", "Google", "document-management", "Cloud-based productivity and collaboration suite", "subscription", 6.00, 1, "cloud", 2006),
        ("Microsoft SharePoint", "Microsoft", "document-management", "Enterprise content management and collaboration", "subscription", 5.00, 1, "both", 2001),
        ("Dropbox Business", "Dropbox Inc", "document-management", "Secure file storage and sharing for teams", "subscription", 15.00, 1, "cloud", 2007),
        ("Box", "Box Inc", "document-management", "Cloud content management and file sharing", "subscription", 15.00, 1, "cloud", 2005),
        ("Notion", "Notion Labs", "document-management", "All-in-one workspace for notes and collaboration", "freemium", 8.00, 1, "cloud", 2013),
        ("Confluence", "Atlassian", "document-management", "Team workspace for knowledge sharing", "freemium", 5.75, 1, "cloud", 2004),
        ("DocuVault", "DocuVault Inc", "document-management", "Secure document management with compliance features", "subscription", 25.00, 1, "both", 2014),

        # Inventory Management (category 12)
        ("TradeGecko", "QuickBooks Commerce", "inventory-management", "Inventory and order management for growing brands", "subscription", 39.00, 1, "cloud", 2012),
        ("Cin7", "Cin7 Ltd", "inventory-management", "Connected inventory management across channels", "subscription", 349.00, 0, "cloud", 2012),
        ("Fishbowl", "Fishbowl Inc", "inventory-management", "Warehouse and manufacturing inventory management", "one-time", 329.00, 1, "on-premise", 2001),
        ("inFlow", "inFlow Inventory", "inventory-management", "Simple inventory management for small businesses", "subscription", 89.00, 1, "both", 2007),
        ("Sortly", "Sortly Inc", "inventory-management", "Visual inventory tracking with barcode scanning", "freemium", 49.00, 1, "cloud", 2014),
        ("DEAR Inventory", "DEAR Systems", "inventory-management", "Multi-channel inventory and order management", "subscription", 249.00, 1, "cloud", 2013),
        ("StockPilot", "StockPilot Systems", "inventory-management", "AI-powered inventory optimization platform", "subscription", 99.00, 1, "cloud", 2020),

        # Learning Management (category 13)
        ("Moodle", "Moodle Pty Ltd", "learning-management", "Open-source learning management system", "free", 0.00, 0, "both", 2002),
        ("Canvas LMS", "Instructure", "learning-management", "Modern LMS for K-12 and higher education", "freemium", 0.00, 1, "cloud", 2011),
        ("Blackboard", "Anthology", "learning-management", "Enterprise learning management platform", "subscription", 9500.00, 0, "both", 1997),
        ("Teachable", "Teachable Inc", "learning-management", "Platform for creating and selling online courses", "freemium", 39.00, 1, "cloud", 2014),
        ("Thinkific", "Thinkific Labs", "learning-management", "All-in-one platform to create online courses", "freemium", 49.00, 1, "cloud", 2012),
        ("TalentLMS", "Epignosis", "learning-management", "Cloud LMS for training employees and customers", "freemium", 69.00, 1, "cloud", 2012),
        ("LearnPath Pro", "LearnPath Inc", "learning-management", "Adaptive learning platform with analytics", "subscription", 89.00, 1, "cloud", 2017),

        # Appointment Scheduling (category 14)
        ("Calendly", "Calendly LLC", "appointment-scheduling", "Automated scheduling for professionals and teams", "freemium", 8.00, 1, "cloud", 2013),
        ("Acuity Scheduling", "Squarespace", "appointment-scheduling", "Online appointment scheduling for businesses", "subscription", 16.00, 1, "cloud", 2006),
        ("SimplyBook.me", "SimplyBook.me", "appointment-scheduling", "Online booking system with marketing tools", "freemium", 8.25, 1, "cloud", 2010),
        ("Setmore", "Setmore", "appointment-scheduling", "Free appointment scheduling with payments", "freemium", 5.00, 1, "cloud", 2011),
        ("Square Appointments", "Block Inc", "appointment-scheduling", "Booking and payment for service businesses", "freemium", 29.00, 1, "cloud", 2014),
        ("Doodle", "Doodle AG", "appointment-scheduling", "Group scheduling and meeting coordination", "freemium", 6.95, 1, "cloud", 2007),
        ("BookWise", "BookWise Tech", "appointment-scheduling", "Smart scheduling with AI-powered availability", "subscription", 15.00, 1, "cloud", 2019),

        # Graphic Design (category 15)
        ("Canva", "Canva Pty Ltd", "graphic-design", "Online graphic design platform for everyone", "freemium", 12.99, 1, "cloud", 2013),
        ("Adobe Creative Cloud", "Adobe", "graphic-design", "Professional creative tools suite", "subscription", 54.99, 1, "both", 1982),
        ("Figma", "Figma Inc", "graphic-design", "Collaborative interface design tool", "freemium", 12.00, 1, "cloud", 2012),
        ("Sketch", "Sketch BV", "graphic-design", "Digital design toolkit for Mac", "subscription", 9.00, 1, "on-premise", 2010),
        ("Affinity Designer", "Serif", "graphic-design", "Professional graphic design software", "one-time", 69.99, 1, "on-premise", 2014),
        ("InVision", "InVision Inc", "graphic-design", "Digital product design and collaboration platform", "freemium", 7.95, 1, "cloud", 2011),
        ("DesignSpark", "DesignSpark Labs", "graphic-design", "AI-assisted design tool for rapid prototyping", "subscription", 19.99, 1, "cloud", 2020),
    ]

    # Map category slugs to IDs
    cat_rows = db.execute("SELECT id, slug FROM categories").fetchall()
    cat_map = {row[1]: row[0] for row in cat_rows}

    for name, vendor, cat_slug, short_desc, pricing, price, trial, deploy, year in products_data:
        cat_id = cat_map[cat_slug]
        product_slug = slugify(name)
        # Handle duplicate slugs
        existing = db.execute("SELECT id FROM products WHERE slug = ?", (product_slug,)).fetchone()
        if existing:
            product_slug = product_slug + "-" + cat_slug.split("-")[0]

        db.execute(
            """INSERT INTO products (name, vendor, slug, short_description, description, category_id,
               pricing_model, starting_price, has_free_trial, deployment, year_founded)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, vendor, product_slug, short_desc,
             _generate_description(name, vendor, short_desc),
             cat_id, pricing, price, trial, deploy, year)
        )

    # --- Product Features ---
    feature_sets = {
        "project-management": ["Task Management", "Gantt Charts", "Kanban Boards", "Time Tracking", "Resource Management", "Collaboration", "Reporting", "File Sharing", "Calendar View", "Agile/Scrum", "Templates", "Automations", "Mobile App", "Integrations", "Portfolio Management"],
        "crm": ["Contact Management", "Pipeline Management", "Email Tracking", "Lead Scoring", "Reporting", "Workflow Automation", "Mobile App", "Email Integration", "Task Management", "Forecasting", "Territory Management", "Custom Fields", "API Access", "Social CRM", "Document Library"],
        "accounting": ["Invoicing", "Expense Tracking", "Bank Reconciliation", "Financial Reports", "Tax Preparation", "Payroll", "Multi-Currency", "Accounts Payable", "Accounts Receivable", "Budgeting", "Inventory Tracking", "Time Tracking", "Receipt Scanning", "Mobile App", "API Access"],
        "hr": ["Employee Database", "Payroll", "Benefits Administration", "Time Off Management", "Performance Reviews", "Recruiting", "Onboarding", "Reporting", "Employee Self-Service", "Compliance", "Time Tracking", "Org Charts", "Document Management", "Mobile App", "Workflow Automation"],
        "marketing-automation": ["Email Marketing", "Landing Pages", "Lead Scoring", "CRM Integration", "A/B Testing", "Analytics", "Social Media", "Drip Campaigns", "Segmentation", "Forms", "Personalization", "ROI Tracking", "Multi-Channel", "Templates", "API Access"],
        "help-desk": ["Ticket Management", "Knowledge Base", "Live Chat", "Email Integration", "SLA Management", "Automation", "Reporting", "Multi-Channel", "Self-Service Portal", "Agent Collision", "Canned Responses", "Customer Satisfaction", "Mobile App", "API Access", "Integrations"],
        "erp": ["Financial Management", "Supply Chain", "Manufacturing", "HR Management", "CRM", "Inventory", "Procurement", "Business Intelligence", "Project Management", "Compliance", "Multi-Company", "Multi-Currency", "Customization", "API Access", "Mobile App"],
        "ecommerce": ["Product Management", "Shopping Cart", "Payment Processing", "Shipping Management", "Inventory", "SEO Tools", "Mobile Commerce", "Multi-Channel", "Analytics", "Coupons/Discounts", "Product Reviews", "Wish Lists", "Abandoned Cart", "Themes/Templates", "API Access"],
        "email-marketing": ["Email Templates", "Drag-and-Drop Editor", "Automation", "A/B Testing", "Segmentation", "Analytics", "List Management", "Landing Pages", "Signup Forms", "Personalization", "Deliverability", "API Access", "Integrations", "Mobile App", "Compliance (GDPR/CAN-SPAM)"],
        "video-conferencing": ["HD Video", "Screen Sharing", "Recording", "Chat", "Virtual Backgrounds", "Breakout Rooms", "Webinars", "Calendar Integration", "Mobile App", "Whiteboard", "Polling", "Hand Raising", "Transcription", "End-to-End Encryption", "Large Meetings"],
        "document-management": ["File Storage", "Version Control", "Collaboration", "Search", "Access Controls", "Sharing", "Templates", "Workflow", "OCR", "Mobile App", "Integrations", "Audit Trail", "Compliance", "eSignature", "API Access"],
        "inventory-management": ["Stock Tracking", "Barcode Scanning", "Order Management", "Multi-Location", "Low Stock Alerts", "Reporting", "Purchase Orders", "Supplier Management", "Batch Tracking", "Integrations", "Mobile App", "Forecasting", "Multi-Channel", "Returns Management", "API Access"],
        "learning-management": ["Course Builder", "Content Library", "Assessments", "Certificates", "Progress Tracking", "Gamification", "Mobile Learning", "SCORM Support", "Reporting", "Social Learning", "Live Classes", "Integrations", "Branding", "Multi-Language", "API Access"],
        "appointment-scheduling": ["Online Booking", "Calendar Sync", "Automated Reminders", "Payment Processing", "Group Scheduling", "Buffer Times", "Custom Branding", "Team Scheduling", "Recurring Appointments", "Time Zone Detection", "Embed Options", "Mobile App", "Integrations", "Waitlist", "API Access"],
        "graphic-design": ["Templates", "Drag-and-Drop Editor", "Photo Editing", "Vector Graphics", "Typography", "Collaboration", "Brand Kit", "Export Options", "Stock Assets", "Animation", "Prototyping", "Version History", "Cloud Storage", "Mobile App", "Plugin Ecosystem"],
    }

    products = db.execute("SELECT p.id, p.name, c.slug as cat_slug FROM products p JOIN categories c ON p.category_id = c.id").fetchall()
    for product in products:
        cat_slug = product[2]
        features = feature_sets.get(cat_slug, [])
        # Assign 6-12 random features to each product
        num_features = random.randint(6, min(12, len(features)))
        selected = random.sample(features, num_features)
        for feat in selected:
            db.execute("INSERT INTO product_features (product_id, feature_name) VALUES (?, ?)",
                       (product[0], feat))

    # --- Screenshots ---
    products = db.execute("SELECT id, name FROM products").fetchall()
    for product in products:
        num_screenshots = random.randint(2, 5)
        for i in range(num_screenshots):
            db.execute(
                "INSERT INTO product_screenshots (product_id, url, caption, sort_order) VALUES (?, ?, ?, ?)",
                (product[0], f"/static/screenshots/placeholder-{i+1}.png",
                 f"{product[1]} - Screenshot {i+1}", i)
            )

    # --- Reviews ---
    random.seed(42)  # Reproducible seed data
    user_ids = [row[0] for row in db.execute("SELECT id FROM users").fetchall()]
    product_rows = db.execute("SELECT id FROM products").fetchall()

    review_titles_positive = [
        "Great software, highly recommend!", "Exactly what we needed",
        "Transformed our workflow", "Best in class solution",
        "Love this tool!", "Outstanding value for money",
        "Easy to use and powerful", "Perfect for our team",
        "Solid product with great support", "Game changer for our business",
        "Impressive features and reliability", "Exceeded our expectations",
        "Simple yet effective", "Great ROI on this investment",
    ]
    review_titles_negative = [
        "Has potential but needs work", "Decent but overpriced",
        "Not what I expected", "Too complicated for small teams",
        "Good features, poor support", "Frustrating user experience",
    ]
    review_titles_neutral = [
        "Does the job adequately", "Solid middle-of-the-road option",
        "Good for certain use cases", "Average but reliable",
    ]

    pros_options = [
        "Easy to set up and get started",
        "Intuitive user interface",
        "Great customer support team",
        "Regular updates and improvements",
        "Excellent integration options",
        "Good value for the price",
        "Comprehensive feature set",
        "Reliable performance",
        "Strong reporting capabilities",
        "Flexible customization options",
        "Good mobile app",
        "Clean and modern design",
        "Fast and responsive",
        "Great collaboration features",
        "Helpful documentation and tutorials",
    ]

    cons_options = [
        "Steep learning curve initially",
        "Some features feel incomplete",
        "Customer support can be slow",
        "Pricing could be more competitive",
        "Limited customization in lower tiers",
        "Mobile app needs improvement",
        "Occasional performance issues",
        "Integration setup can be complex",
        "Reporting could be more detailed",
        "UI feels cluttered at times",
        "Limited offline functionality",
        "Some bugs in recent updates",
        "Onboarding could be smoother",
        "Advanced features require higher plans",
        "Export options are limited",
    ]

    review_bodies = [
        "We've been using this software for about {months} months and it has significantly improved our team's productivity. The initial setup was straightforward and we were able to onboard our team quickly.",
        "After evaluating several options, we chose this tool and have been mostly satisfied. It handles our day-to-day needs well, though there are a few areas where competitors offer more.",
        "This has become an essential part of our daily operations. The team adopted it quickly and we've seen measurable improvements in our workflow efficiency.",
        "I'd recommend this to anyone looking for a reliable solution in this space. It's not perfect, but it delivers solid value and the development team is clearly committed to improvement.",
        "We switched from a competitor about {months} months ago and the transition was worth it. Better features, better support, and a more intuitive interface.",
        "As a {role} at a {size} company, this tool addresses most of our needs. Some enterprise features are missing but it's great for our current scale.",
        "The platform has grown significantly since we first started using it. Each update brings meaningful improvements and the roadmap looks promising.",
        "Solid software that does what it promises. No flashy features that don't work - just reliable tools that help us get work done.",
    ]

    for product in product_rows:
        num_reviews = random.randint(3, 15)
        total_rating = 0
        for _ in range(num_reviews):
            rating = random.choices([5, 4, 3, 2, 1], weights=[35, 30, 20, 10, 5])[0]
            total_rating += rating

            if rating >= 4:
                title = random.choice(review_titles_positive)
            elif rating <= 2:
                title = random.choice(review_titles_negative)
            else:
                title = random.choice(review_titles_neutral)

            body = random.choice(review_bodies).format(
                months=random.randint(2, 24),
                role=random.choice(["manager", "director", "analyst", "developer", "administrator"]),
                size=random.choice(["small", "mid-size", "growing", "50-person", "200-person"])
            )

            num_pros = random.randint(1, 3)
            num_cons = random.randint(1, 3)
            pros = "\n".join(random.sample(pros_options, num_pros))
            cons = "\n".join(random.sample(cons_options, num_cons))

            user_id = random.choice(user_ids)
            days_ago = random.randint(1, 730)
            created_at = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d %H:%M:%S")

            db.execute(
                """INSERT INTO reviews (product_id, user_id, rating, title, body, pros, cons,
                   recommend, created_at, helpful_count) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (product[0], user_id, rating, title, body, pros, cons,
                 1 if rating >= 3 else 0, created_at, random.randint(0, 50))
            )

        # Update product rating
        avg_rating = round(total_rating / num_reviews, 1)
        db.execute(
            "UPDATE products SET overall_rating = ?, num_reviews = ? WHERE id = ?",
            (avg_rating, num_reviews, product[0])
        )

    # Update category product counts
    db.execute("""
        UPDATE categories SET product_count = (
            SELECT COUNT(*) FROM products WHERE products.category_id = categories.id
        )
    """)

    db.commit()
    db.close()


def _generate_description(name, vendor, short_desc):
    """Generate a longer description for a product."""
    templates = [
        f"{name} by {vendor} is a comprehensive solution designed to help businesses streamline their operations. {short_desc}. With a focus on usability and powerful features, {name} serves teams of all sizes from startups to enterprise organizations. The platform offers robust integrations, detailed analytics, and a modern interface that teams can adopt quickly.",
        f"Built by {vendor}, {name} provides organizations with the tools they need to succeed in today's competitive landscape. {short_desc}. Whether you're a small team just getting started or a large enterprise with complex requirements, {name} scales to meet your needs with flexible pricing and deployment options.",
        f"{name} from {vendor} is trusted by thousands of businesses worldwide. {short_desc}. The platform combines powerful functionality with an intuitive design, making it accessible for users at all technical levels. Regular updates ensure that {name} stays ahead of industry trends and customer needs.",
    ]
    return random.choice(templates)


# ---------------------------------------------------------------------------
# Auth helpers and user object
# ---------------------------------------------------------------------------

class AttrDict(dict):
    """Dict subclass that allows attribute access. Supports nested access like obj.category.slug."""
    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError:
            raise AttributeError(key)

    def __setattr__(self, key, value):
        self[key] = value


class UserProxy:
    """Proxy object for the current user, compatible with templates expecting .is_authenticated and .name."""
    def __init__(self, user_dict=None):
        self._user = user_dict

    @property
    def is_authenticated(self):
        return self._user is not None

    @property
    def name(self):
        if self._user:
            return self._user.get('display_name', self._user.get('username', ''))
        return ''

    @property
    def email(self):
        if self._user:
            return self._user.get('email', '')
        return ''

    @property
    def created_at(self):
        if self._user:
            raw = self._user.get('created_at', '')
            if isinstance(raw, datetime):
                return raw
            if raw:
                try:
                    return datetime.strptime(raw, "%Y-%m-%d %H:%M:%S")
                except (ValueError, TypeError):
                    pass
        return None

    def __getitem__(self, key):
        if self._user:
            return self._user[key]
        raise KeyError(key)

    def __getattr__(self, key):
        if key.startswith('_'):
            raise AttributeError(key)
        if self._user and key in self._user:
            return self._user[key]
        raise AttributeError(key)

    def get(self, key, default=None):
        if self._user:
            return self._user.get(key, default)
        return default

    def __bool__(self):
        return self._user is not None


def login_required(f):
    """Decorator to require login for a route."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def get_current_user():
    """Get the currently logged-in user as a UserProxy."""
    if 'user_id' in session:
        user_dict = query_db("SELECT * FROM users WHERE id = ?", [session['user_id']], one=True)
        return UserProxy(user_dict)
    return UserProxy(None)


@app.context_processor
def inject_globals():
    """Make current_user and other globals available in all templates."""
    footer_cats = query_db("SELECT * FROM categories ORDER BY product_count DESC LIMIT 8")
    return {
        'current_user': get_current_user(),
        'now': datetime.now(),
        'footer_categories': footer_cats,
    }


def _enrich_product(row):
    """Convert a product query row to an AttrDict with nested category object."""
    d = AttrDict(row)
    d['category'] = AttrDict({
        'name': row.get('category_name', ''),
        'slug': row.get('category_slug', ''),
    })
    return d


def _enrich_products(rows):
    """Enrich a list of product dicts with nested category objects."""
    return [_enrich_product(r) for r in rows]


def _parse_datetime(s):
    """Parse a datetime string, returning a datetime object or None."""
    if isinstance(s, datetime):
        return s
    if s:
        try:
            return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            pass
    return None


# ---------------------------------------------------------------------------
# Routes - using endpoint names that match the existing templates
# ---------------------------------------------------------------------------

@app.route('/')
def index():
    """Homepage with hero section, search bar, popular categories, featured software."""
    top_categories = query_db("SELECT * FROM categories ORDER BY product_count DESC")
    popular_products = _enrich_products(query_db(
        """SELECT p.id, p.name, p.slug, p.vendor, p.overall_rating as avg_rating,
                  p.num_reviews as review_count, p.logo_url as logo,
                  p.short_description, p.pricing_model, p.starting_price,
                  c.name as category_name, c.slug as category_slug
           FROM products p
           JOIN categories c ON p.category_id = c.id
           ORDER BY p.num_reviews DESC, p.overall_rating DESC LIMIT 8"""
    ))
    recent_reviews = query_db(
        """SELECT r.id, r.rating, r.title, r.body, r.created_at,
                  u.display_name as user_name,
                  p.name as product_name, p.slug as product_slug,
                  c.name as category_name
           FROM reviews r
           JOIN users u ON r.user_id = u.id
           JOIN products p ON r.product_id = p.id
           JOIN categories c ON p.category_id = c.id
           ORDER BY r.created_at DESC LIMIT 6"""
    )
    # Transform recent_reviews to have nested product object for template compatibility
    transformed_reviews = []
    for review in recent_reviews:
        r = AttrDict(review)
        r['product'] = AttrDict({
            'name': review['product_name'],
            'slug': review['product_slug'],
            'category': review['category_name'],
        })
        # Parse created_at to datetime for .strftime() in template
        try:
            r['created_at'] = datetime.strptime(review['created_at'], "%Y-%m-%d %H:%M:%S")
        except (ValueError, TypeError):
            r['created_at'] = None
        transformed_reviews.append(r)

    total_products = query_db("SELECT COUNT(*) as count FROM products", one=True)['count']
    total_reviews = query_db("SELECT COUNT(*) as count FROM reviews", one=True)['count']
    return render_template('index.html',
                           top_categories=top_categories,
                           popular_products=popular_products,
                           recent_reviews=transformed_reviews,
                           total_products=total_products,
                           total_reviews=total_reviews)


@app.route('/categories')
def categories():
    """Browse all software categories."""
    all_categories = query_db("SELECT * FROM categories ORDER BY name")
    return render_template('categories.html', categories=all_categories)


@app.route('/software/<slug>')
def category(slug):
    """List products in a category with filters, sorting, and pagination."""
    cat = query_db("SELECT * FROM categories WHERE slug = ?", [slug], one=True)
    if not cat:
        abort(404)

    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 20

    # Filters - support multi-value checkboxes from template
    pricing_values = request.args.getlist('pricing')
    deployment_values = request.args.getlist('deployment')
    min_rating = request.args.get('rating', type=float)
    has_free_trial = request.args.get('free_trial', type=int)

    # Sort
    sort = request.args.get('sort', 'relevance')
    sort_map = {
        'relevance': 'p.num_reviews DESC, p.overall_rating DESC',
        'sponsored': 'p.num_reviews DESC, p.overall_rating DESC',
        'rating': 'p.overall_rating DESC, p.num_reviews DESC',
        'highest_rated': 'p.overall_rating DESC, p.num_reviews DESC',
        'reviews': 'p.num_reviews DESC',
        'most_reviews': 'p.num_reviews DESC',
        'name': 'p.name ASC',
        'alphabetical': 'p.name ASC',
    }
    order_by = sort_map.get(sort, sort_map['relevance'])

    # Build query
    where_clauses = ["p.category_id = ?"]
    params = [cat['id']]

    if pricing_values:
        placeholders = ','.join('?' * len(pricing_values))
        where_clauses.append(f"p.pricing_model IN ({placeholders})")
        params.extend(pricing_values)
    if deployment_values:
        placeholders = ','.join('?' * len(deployment_values))
        where_clauses.append(f"p.deployment IN ({placeholders})")
        params.extend(deployment_values)
    if min_rating:
        where_clauses.append("p.overall_rating >= ?")
        params.append(min_rating)
    if has_free_trial:
        where_clauses.append("p.has_free_trial = 1")

    where_sql = " AND ".join(where_clauses)

    # Count total results
    count_sql = f"SELECT COUNT(*) as count FROM products p WHERE {where_sql}"
    total = query_db(count_sql, params, one=True)['count']
    total_pages = math.ceil(total / per_page) if total > 0 else 1

    # Fetch products
    offset = (page - 1) * per_page
    products_sql = f"""
        SELECT p.id, p.name, p.slug, p.vendor, p.short_description,
               p.overall_rating as avg_rating, p.num_reviews as review_count,
               p.pricing_model, p.starting_price, p.has_free_trial,
               p.deployment, p.logo_url as logo,
               c.name as category_name, c.slug as category_slug
        FROM products p
        JOIN categories c ON p.category_id = c.id
        WHERE {where_sql}
        ORDER BY {order_by}
        LIMIT ? OFFSET ?
    """
    products = _enrich_products(query_db(products_sql, params + [per_page, offset]))

    # Build pagination object for template
    pagination = {
        'page': page,
        'pages': total_pages,
        'has_prev': page > 1,
        'has_next': page < total_pages,
        'total': total,
    }

    return render_template('category.html',
                           category=cat,
                           products=products,
                           pagination=pagination,
                           sort=sort)


@app.route('/product/<slug>')
def product(slug):
    """Individual product page with full details."""
    prod = query_db(
        """SELECT p.*, p.overall_rating as avg_rating, p.num_reviews as review_count,
                  p.logo_url as logo,
                  c.name as category_name, c.slug as category_slug
           FROM products p JOIN categories c ON p.category_id = c.id
           WHERE p.slug = ?""",
        [slug], one=True
    )
    if not prod:
        abort(404)

    prod = _enrich_product(prod)
    product_id = prod['id']

    # Features
    features = query_db(
        "SELECT feature_name FROM product_features WHERE product_id = ?",
        [product_id]
    )

    # Screenshots
    screenshots = query_db(
        "SELECT * FROM product_screenshots WHERE product_id = ? ORDER BY sort_order",
        [product_id]
    )

    # Reviews with sort
    review_sort = request.args.get('review_sort', 'newest')
    review_sort_map = {
        'newest': 'r.created_at DESC',
        'oldest': 'r.created_at ASC',
        'highest': 'r.rating DESC',
        'lowest': 'r.rating ASC',
        'helpful': 'r.helpful_count DESC',
    }
    review_order = review_sort_map.get(review_sort, 'r.created_at DESC')

    reviews_raw = query_db(
        f"""SELECT r.*, u.display_name, u.company, u.role as user_role
            FROM reviews r JOIN users u ON r.user_id = u.id
            WHERE r.product_id = ?
            ORDER BY {review_order}""",
        [product_id]
    )
    # Convert review created_at to datetime for .strftime() in templates
    reviews = []
    for r in reviews_raw:
        review = AttrDict(r)
        review['created_at'] = _parse_datetime(r['created_at'])
        reviews.append(review)

    # Rating breakdown
    rating_breakdown = {}
    for i in range(1, 6):
        count = query_db(
            "SELECT COUNT(*) as count FROM reviews WHERE product_id = ? AND rating = ?",
            [product_id, i], one=True
        )['count']
        rating_breakdown[i] = count

    # Pros/cons summary (most common)
    all_pros = []
    all_cons = []
    for review in reviews:
        if review['pros']:
            all_pros.extend([p for p in review['pros'].split('\n') if p.strip()])
        if review['cons']:
            all_cons.extend([c for c in review['cons'].split('\n') if c.strip()])

    top_pros = [item for item, _ in Counter(all_pros).most_common(5)]
    top_cons = [item for item, _ in Counter(all_cons).most_common(5)]

    # Similar products / alternatives
    alternatives = _enrich_products(query_db(
        """SELECT p.id, p.name, p.slug, p.vendor, p.overall_rating as avg_rating,
                  p.num_reviews as review_count, p.logo_url as logo,
                  c.name as category_name, c.slug as category_slug
           FROM products p
           JOIN categories c ON p.category_id = c.id
           WHERE p.category_id = ? AND p.id != ?
           ORDER BY p.overall_rating DESC LIMIT 5""",
        [prod['category_id'], product_id]
    ))

    return render_template('product.html',
                           product=prod,
                           features=features,
                           screenshots=screenshots,
                           reviews=reviews,
                           rating_breakdown=rating_breakdown,
                           top_pros=top_pros,
                           top_cons=top_cons,
                           alternatives=alternatives,
                           review_sort=review_sort)


@app.route('/search')
def search():
    """Search products by name/description with filters."""
    q = request.args.get('q', '').strip()
    page = request.args.get('page', 1, type=int)
    per_page = 20

    # Filters
    pricing_values = request.args.getlist('pricing')
    deployment_values = request.args.getlist('deployment')
    min_rating = request.args.get('rating', type=float)
    has_free_trial = request.args.get('free_trial', type=int)
    category_slug = request.args.get('category')

    if not q:
        all_categories = query_db("SELECT * FROM categories ORDER BY name")
        return render_template('search.html', products=[], query='', total=0,
                               page=1, total_pages=1, filters={},
                               categories=all_categories, pagination=None)

    # Build search query
    where_clauses = ["(p.name LIKE ? OR p.short_description LIKE ? OR p.description LIKE ?)"]
    search_term = f"%{q}%"
    params = [search_term, search_term, search_term]

    if pricing_values:
        placeholders = ','.join('?' * len(pricing_values))
        where_clauses.append(f"p.pricing_model IN ({placeholders})")
        params.extend(pricing_values)
    if deployment_values:
        placeholders = ','.join('?' * len(deployment_values))
        where_clauses.append(f"p.deployment IN ({placeholders})")
        params.extend(deployment_values)
    if min_rating:
        where_clauses.append("p.overall_rating >= ?")
        params.append(min_rating)
    if has_free_trial:
        where_clauses.append("p.has_free_trial = 1")
    if category_slug:
        where_clauses.append("c.slug = ?")
        params.append(category_slug)

    where_sql = " AND ".join(where_clauses)

    # Count
    count_sql = f"""SELECT COUNT(*) as count FROM products p
                    JOIN categories c ON p.category_id = c.id
                    WHERE {where_sql}"""
    total = query_db(count_sql, params, one=True)['count']
    total_pages = math.ceil(total / per_page) if total > 0 else 1

    # Fetch
    offset = (page - 1) * per_page
    products_sql = f"""
        SELECT p.id, p.name, p.slug, p.vendor, p.short_description,
               p.overall_rating as avg_rating, p.num_reviews as review_count,
               p.pricing_model, p.starting_price, p.has_free_trial,
               p.deployment, p.logo_url as logo,
               c.name as category_name, c.slug as category_slug
        FROM products p
        JOIN categories c ON p.category_id = c.id
        WHERE {where_sql}
        ORDER BY p.overall_rating DESC, p.num_reviews DESC
        LIMIT ? OFFSET ?
    """
    products = _enrich_products(query_db(products_sql, params + [per_page, offset]))

    all_categories = query_db("SELECT * FROM categories ORDER BY name")

    pagination = {
        'page': page,
        'pages': total_pages,
        'has_prev': page > 1,
        'has_next': page < total_pages,
        'total': total,
    }

    return render_template('search.html',
                           products=products,
                           query=q,
                           total=total,
                           page=page,
                           total_pages=total_pages,
                           categories=all_categories,
                           pagination=pagination,
                           filters={
                               'pricing': pricing_values,
                               'deployment': deployment_values,
                               'rating': min_rating,
                               'free_trial': has_free_trial,
                               'category': category_slug,
                           })


@app.route('/compare')
def compare():
    """Side-by-side comparison of products."""
    product_ids_str = request.args.get('products', '')
    if not product_ids_str:
        return render_template('compare.html', products=[], features_matrix={}, all_features=[])

    try:
        product_ids = [int(x.strip()) for x in product_ids_str.split(',') if x.strip()]
    except ValueError:
        abort(400)

    if len(product_ids) > 5:
        product_ids = product_ids[:5]

    products = []
    for pid in product_ids:
        prod = query_db(
            """SELECT p.*, p.overall_rating as avg_rating, p.num_reviews as review_count,
                      p.logo_url as logo,
                      c.name as category_name, c.slug as category_slug
               FROM products p JOIN categories c ON p.category_id = c.id
               WHERE p.id = ?""",
            [pid], one=True
        )
        if prod:
            features = query_db(
                "SELECT feature_name FROM product_features WHERE product_id = ?",
                [pid]
            )
            prod = _enrich_product(prod)
            prod['features'] = [f['feature_name'] for f in features]
            products.append(prod)

    # Build feature matrix
    all_features = set()
    for p in products:
        all_features.update(p['features'])
    all_features = sorted(all_features)

    features_matrix = {}
    for feat in all_features:
        features_matrix[feat] = {p['id']: feat in p['features'] for p in products}

    return render_template('compare.html',
                           products=products,
                           features_matrix=features_matrix,
                           all_features=all_features)


@app.route('/write-review')
@login_required
def write_review_select():
    """Page to select which product to review."""
    products = query_db(
        "SELECT id, name, slug, vendor FROM products ORDER BY name"
    )
    return render_template('write_review_select.html', products=products)


@app.route('/product/<product_slug>/write-review', methods=['GET', 'POST'])
@login_required
def write_review(product_slug):
    """Review submission form."""
    prod = query_db("SELECT * FROM products WHERE slug = ?", [product_slug], one=True)
    if not prod:
        abort(404)

    prod = _enrich_product(dict(prod))

    if request.method == 'POST':
        rating = request.form.get('rating', type=int)
        title = request.form.get('title', '').strip()
        body = request.form.get('body', '').strip()
        pros = request.form.get('pros', '').strip()
        cons = request.form.get('cons', '').strip()
        recommend = 1 if request.form.get('recommend') == 'yes' else 0

        # Validation
        errors = []
        if not rating or rating < 1 or rating > 5:
            errors.append("Please select a rating between 1 and 5.")
        if not title:
            errors.append("Please provide a review title.")
        if len(title) > 200:
            errors.append("Title must be under 200 characters.")

        if errors:
            return render_template('write_review.html', product=prod,
                                   errors=errors, form=request.form)

        # Insert review
        execute_db(
            """INSERT INTO reviews (product_id, user_id, rating, title, body, pros, cons, recommend)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (prod['id'], session['user_id'], rating, title, body, pros, cons, recommend)
        )

        # Update product rating
        stats = query_db(
            "SELECT AVG(rating) as avg_rating, COUNT(*) as count FROM reviews WHERE product_id = ?",
            [prod['id']], one=True
        )
        execute_db(
            "UPDATE products SET overall_rating = ?, num_reviews = ? WHERE id = ?",
            (round(stats['avg_rating'], 1), stats['count'], prod['id'])
        )

        flash('Your review has been submitted successfully!', 'success')
        return redirect(url_for('product', slug=product_slug))

    return render_template('write_review.html', product=prod, errors=[], form={})


# Also support product_id based write-review for backwards compatibility
@app.route('/product/<int:product_id>/write-review', methods=['GET', 'POST'])
@login_required
def write_review_by_id(product_id):
    """Review submission form (by product ID)."""
    prod = query_db("SELECT * FROM products WHERE id = ?", [product_id], one=True)
    if not prod:
        abort(404)
    return redirect(url_for('write_review', slug=prod['slug']))


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page."""
    if request.method == 'POST':
        username = request.form.get('username', '').strip() or request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()

        user = query_db(
            "SELECT * FROM users WHERE (username = ? OR email = ?) AND password_hash = ?",
            [username, username, hash_password(password)], one=True
        )

        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            flash(f'Welcome back, {user["display_name"]}!', 'success')
            next_url = request.args.get('next', url_for('index'))
            return redirect(next_url)
        else:
            flash('Invalid username or password.', 'error')

    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """Registration page."""
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        display_name = request.form.get('display_name', '').strip()
        company = request.form.get('company', '').strip()
        role = request.form.get('role', '').strip()

        errors = []
        if not username or len(username) < 3:
            errors.append("Username must be at least 3 characters.")
        if not email or '@' not in email:
            errors.append("Please provide a valid email address.")
        if not password or len(password) < 6:
            errors.append("Password must be at least 6 characters.")

        # Check uniqueness
        existing = query_db("SELECT id FROM users WHERE username = ? OR email = ?",
                            [username, email], one=True)
        if existing:
            errors.append("Username or email already exists.")

        if errors:
            return render_template('register.html', errors=errors, form=request.form)

        user_id = execute_db(
            """INSERT INTO users (username, email, password_hash, display_name, company, role)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (username, email, hash_password(password), display_name or username, company, role)
        )

        session['user_id'] = user_id
        session['username'] = username
        flash('Account created successfully! Welcome to Capterra.', 'success')
        return redirect(url_for('index'))

    return render_template('register.html', errors=[], form={})


@app.route('/logout')
def logout():
    """Log out the user."""
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


@app.route('/profile')
@login_required
def profile():
    """User profile with their reviews and settings."""
    user = get_current_user()
    raw_reviews = query_db(
        """SELECT r.*, p.name as product_name, p.slug as product_slug, p.id as product_id
           FROM reviews r JOIN products p ON r.product_id = p.id
           WHERE r.user_id = ?
           ORDER BY r.created_at DESC""",
        [session['user_id']]
    )
    # Transform reviews to have nested product object and datetime
    reviews = []
    for r in raw_reviews:
        review = AttrDict(r)
        review['product'] = AttrDict({
            'name': r['product_name'],
            'slug': r['product_slug'],
            'id': r['product_id'],
        })
        review['created_at'] = _parse_datetime(r['created_at'])
        reviews.append(review)
    return render_template('profile.html', user=user, reviews=reviews)


@app.route('/review/<int:review_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_review(review_id):
    """Edit a review (stub)."""
    review = query_db("SELECT * FROM reviews WHERE id = ? AND user_id = ?",
                       [review_id, session['user_id']], one=True)
    if not review:
        abort(404)
    prod = query_db("SELECT * FROM products WHERE id = ?", [review['product_id']], one=True)
    if not prod:
        abort(404)

    if request.method == 'POST':
        rating = request.form.get('rating', type=int)
        title = request.form.get('title', '').strip()
        body = request.form.get('body', '').strip()
        pros = request.form.get('pros', '').strip()
        cons = request.form.get('cons', '').strip()

        if rating and title:
            execute_db(
                "UPDATE reviews SET rating=?, title=?, body=?, pros=?, cons=? WHERE id=? AND user_id=?",
                (rating, title, body, pros, cons, review_id, session['user_id'])
            )
            # Recalculate product rating
            stats = query_db(
                "SELECT AVG(rating) as avg_rating, COUNT(*) as count FROM reviews WHERE product_id = ?",
                [review['product_id']], one=True
            )
            execute_db(
                "UPDATE products SET overall_rating = ?, num_reviews = ? WHERE id = ?",
                (round(stats['avg_rating'], 1), stats['count'], review['product_id'])
            )
            flash('Review updated successfully.', 'success')
        return redirect(url_for('profile'))

    return render_template('write_review.html', product=prod, errors=[], form=review)


@app.route('/review/<int:review_id>/delete', methods=['POST'])
@login_required
def delete_review(review_id):
    """Delete a review."""
    review = query_db("SELECT * FROM reviews WHERE id = ? AND user_id = ?",
                       [review_id, session['user_id']], one=True)
    if not review:
        abort(404)
    product_id = review['product_id']
    execute_db("DELETE FROM reviews WHERE id = ? AND user_id = ?",
               (review_id, session['user_id']))
    # Recalculate product rating
    stats = query_db(
        "SELECT AVG(rating) as avg_rating, COUNT(*) as count FROM reviews WHERE product_id = ?",
        [product_id], one=True
    )
    new_rating = round(stats['avg_rating'], 1) if stats['avg_rating'] else 0
    execute_db(
        "UPDATE products SET overall_rating = ?, num_reviews = ? WHERE id = ?",
        (new_rating, stats['count'], product_id)
    )
    flash('Review deleted.', 'success')
    return redirect(url_for('profile'))


# ---------------------------------------------------------------------------
# API routes
# ---------------------------------------------------------------------------

@app.route('/api/search-suggestions')
def api_search_suggestions():
    """Return search suggestions for autocomplete."""
    q = request.args.get('q', '').strip()
    if len(q) < 2:
        return jsonify([])
    results = query_db(
        "SELECT id, name, slug, vendor, category_id FROM products WHERE name LIKE ? OR vendor LIKE ? LIMIT 8",
        (f'%{q}%', f'%{q}%')
    )
    suggestions = []
    for r in results:
        cat = query_db("SELECT name FROM categories WHERE id = ?", (r['category_id'],), one=True)
        suggestions.append({
            'id': r['id'],
            'name': r['name'],
            'slug': r['slug'],
            'vendor': r['vendor'],
            'category': cat['name'] if cat else ''
        })
    return jsonify(suggestions)


@app.route('/api/logout', methods=['POST'])
def api_logout():
    """Logout via API."""
    session.clear()
    return jsonify({'status': 'ok'})


# ---------------------------------------------------------------------------
# Hidden env-support routes
# ---------------------------------------------------------------------------

@app.route('/env/reset', methods=['GET', 'POST'])
def env_reset():
    """Reset database to seed state."""
    db_path = app.config['DATABASE']
    # Close current connection if open
    db = g.pop('db', None)
    if db is not None:
        db.close()
    if os.path.exists(db_path):
        os.remove(db_path)
    init_db()
    seed_database()
    return jsonify({'status': 'ok', 'message': 'Database reset to seed state'})


@app.route('/env/state')
def env_state():
    """Return current state as JSON."""
    state = {
        'categories': query_db("SELECT * FROM categories ORDER BY id"),
        'products_count': query_db("SELECT COUNT(*) as count FROM products", one=True)['count'],
        'reviews_count': query_db("SELECT COUNT(*) as count FROM reviews", one=True)['count'],
        'users_count': query_db("SELECT COUNT(*) as count FROM users", one=True)['count'],
        'products_sample': query_db("SELECT id, name, slug, vendor, overall_rating, num_reviews FROM products LIMIT 20"),
        'session': {
            'user_id': session.get('user_id'),
            'username': session.get('username'),
        }
    }
    return jsonify(state)


@app.route('/env/health')
def env_health():
    """Health check endpoint."""
    try:
        count = query_db("SELECT COUNT(*) as count FROM products", one=True)['count']
        return jsonify({
            'status': 'healthy',
            'database': 'connected',
            'products': count,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({'status': 'unhealthy', 'error': str(e)}), 500


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(e):
    try:
        return render_template('404.html'), 404
    except Exception:
        return "<h1>404 - Not Found</h1><p>The page you requested could not be found.</p>", 404


@app.errorhandler(500)
def server_error(e):
    try:
        return render_template('500.html'), 500
    except Exception:
        return "<h1>500 - Internal Server Error</h1><p>Something went wrong.</p>", 500


# ---------------------------------------------------------------------------
# Template filters
# ---------------------------------------------------------------------------

@app.template_filter('star_rating')
def star_rating_filter(rating):
    """Convert a numeric rating to star display."""
    full_stars = int(rating)
    half_star = 1 if rating - full_stars >= 0.5 else 0
    empty_stars = 5 - full_stars - half_star
    return ('★' * full_stars) + ('½' * half_star) + ('☆' * empty_stars)


@app.template_filter('price_display')
def price_display_filter(product):
    """Format price for display."""
    if product['pricing_model'] == 'free':
        return 'Free'
    elif product['starting_price'] == 0:
        return 'Free'
    else:
        return f"From ${product['starting_price']:.2f}/mo"


@app.template_filter('time_ago')
def time_ago_filter(date_string):
    """Convert date to relative time."""
    if not date_string:
        return ''
    try:
        if isinstance(date_string, datetime):
            date = date_string
        else:
            date = datetime.strptime(date_string, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return str(date_string)
    diff = datetime.now() - date
    days = diff.days
    if days == 0:
        return "Today"
    elif days == 1:
        return "Yesterday"
    elif days < 7:
        return f"{days} days ago"
    elif days < 30:
        weeks = days // 7
        return f"{weeks} week{'s' if weeks > 1 else ''} ago"
    elif days < 365:
        months = days // 30
        return f"{months} month{'s' if months > 1 else ''} ago"
    else:
        years = days // 365
        return f"{years} year{'s' if years > 1 else ''} ago"


# ---------------------------------------------------------------------------
# Application startup
# ---------------------------------------------------------------------------

def create_app():
    """Application factory - initialize DB and seed if needed."""
    init_db()
    seed_database()
    return app


# Auto-initialize on import
init_db()
seed_database()


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
