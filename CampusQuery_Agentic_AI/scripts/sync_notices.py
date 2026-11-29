from app.agent import sync_official_notices

if __name__ == '__main__':
    count = sync_official_notices()
    print(f'[SUCCESS] Synced & indexed {count} official university notice records.')
