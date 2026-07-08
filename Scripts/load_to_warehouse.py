import pandas as pd
from sqlalchemy import create_engine, text
import logging
import os

# Configuration
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def load_data_warehouse():
    # Connexion à SQLite (le fichier sera créé automatiquement)
    db_path = 'data_warehouse/olist_dw.db'
    engine = create_engine(f'sqlite:///{db_path}')
    
    logger.info("=" * 70)
    logger.info("🗄️ CHARGEMENT DU DATA WAREHOUSE (SQLite)")
    logger.info("=" * 70)
    
    # Dictionnaire des tables à charger
    tables = {
        'dim_customers': 'data_warehouse/processed/dim_customers.csv',
        'dim_sellers': 'data_warehouse/processed/dim_sellers.csv',
        'dim_products': 'data_warehouse/processed/dim_products.csv',
        'dim_date': 'data_warehouse/processed/dim_date.csv',
        'fact_sales': 'data_warehouse/processed/fact_sales.csv'
    }
    
    # ---------------------------------------------------------
    # 1. CHARGEMENT DES TABLES
    # ---------------------------------------------------------
    for table_name, filepath in tables.items():
        if os.path.exists(filepath):
            logger.info(f"Chargement de {table_name}...")
            df = pd.read_csv(filepath)
            df.to_sql(table_name, engine, if_exists='replace', index=False)
            logger.info(f"✅ {len(df)} lignes chargées dans {table_name}")
        else:
            logger.error(f"Fichier manquant: {filepath}")
    
    # ---------------------------------------------------------
    # 2. CRÉATION DES VUES ANALYTIQUES (Pour le Business)
    # ---------------------------------------------------------
    logger.info("📈 Création des Vues Analytiques pour le Business...")
    
    with engine.connect() as conn:
        # VUE 1: Revenus par Catégorie de Produit
        conn.execute(text("""
            CREATE VIEW IF NOT EXISTS v_revenue_by_category AS
            SELECT 
                p.product_category_name_english AS category,
                ROUND(SUM(f.total_revenue), 2) AS total_revenue,
                COUNT(f.order_id) AS number_of_sales
            FROM fact_sales f
            JOIN dim_products p ON f.product_id = p.product_id
            GROUP BY category
            ORDER BY total_revenue DESC
        """))
        
        # VUE 2: Top 10 des Vendeurs par Revenus
        conn.execute(text("""
            CREATE VIEW IF NOT EXISTS v_top_sellers AS
            SELECT 
                s.seller_id,
                s.seller_city,
                ROUND(SUM(f.total_revenue), 2) AS total_revenue
            FROM fact_sales f
            JOIN dim_sellers s ON f.seller_id = s.seller_id
            GROUP BY s.seller_id, s.seller_city
            ORDER BY total_revenue DESC
            LIMIT 10
        """))
        
        # VUE 3: Revenus par Etat du Client
        conn.execute(text("""
            CREATE VIEW IF NOT EXISTS v_revenue_by_state AS
            SELECT 
                c.customer_state AS state,
                ROUND(SUM(f.total_revenue), 2) AS total_revenue,
                COUNT(DISTINCT c.customer_id) AS unique_customers
            FROM fact_sales f
            JOIN dim_customers c ON f.customer_id = c.customer_id
            GROUP BY state
            ORDER BY total_revenue DESC
        """))
        
        conn.commit()
    
    logger.info("✅ Vues analytiques créées")
    
    # ---------------------------------------------------------
    # 3. TEST ET DÉMONSTRATION
    # ---------------------------------------------------------
    logger.info("=" * 70)
    logger.info("🔍 DÉMONSTRATION - Requêtes du Business")
    logger.info("=" * 70)
    
    # Top 5 des catégories
    logger.info("\n📊 Top 5 Catégories (Revenus):")
    result_cat = pd.read_sql("SELECT * FROM v_revenue_by_category LIMIT 5", engine)
    print(result_cat.to_string(index=False))
    
    # Top 5 des états
    logger.info("\n🗺️ Top 5 Etats (Revenus):")
    result_state = pd.read_sql("SELECT * FROM v_revenue_by_state LIMIT 5", engine)
    print(result_state.to_string(index=False))
    
    logger.info("\n" + "=" * 70)
    logger.info("✅ DATA WAREHOUSE OPÉRATIONNEL")
    logger.info("=" * 70)

if __name__ == "__main__":
    load_data_warehouse()