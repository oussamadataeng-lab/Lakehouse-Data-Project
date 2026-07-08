import boto3
import os
from dotenv import load_dotenv
import logging

# Configuration
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Charger les variables d'environnement
load_dotenv()

def upload_raw_data_to_s3():
    # Connexion à MinIO (Cloud Local)
    s3_client = boto3.client(
        's3',
        aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
        region_name=os.getenv('AWS_REGION'),
        endpoint_url=os.getenv('S3_ENDPOINT_URL')
    )
    
    bucket_name = os.getenv('S3_BUCKET_NAME')
    local_folder = 'data_lake/raw'
    
    # Créer le bucket s'il n'existe pas
    try:
        s3_client.create_bucket(Bucket=bucket_name)
        logger.info(f"Bucket '{bucket_name}' créé avec succès.")
    except s3_client.exceptions.BucketAlreadyOwnedByYou:
        logger.info(f"Bucket '{bucket_name}' déjà existant.")
    except Exception as e:
        logger.info(f"Le bucket existe probablement déjà : {str(e)}")
    
    logger.info(f"Connexion au Data Lake Local (MinIO): {bucket_name}")
    
    # Uploader chaque fichier CSV
    for filename in os.listdir(local_folder):
        if filename.endswith('.csv'):
            local_path = os.path.join(local_folder, filename)
            s3_path = f'raw-data/{filename}'
            
            try:
                s3_client.upload_file(local_path, bucket_name, s3_path)
                logger.info(f"Fichier uploade avec succes: {filename} -> {s3_path}")
            except Exception as e:
                logger.error(f"Erreur lors de l'upload de {filename}: {str(e)}")
    
    logger.info("Upload Cloud Local termine !")

if __name__ == "__main__":
    upload_raw_data_to_s3()