import matplotlib.pyplot as plt
from pathlib import Path

def render(name, actors, messages, out):
    fig,ax=plt.subplots(figsize=(max(10,len(actors)*2.1),len(messages)*.48+1.6)); ax.set_xlim(-.6,len(actors)-.4); ax.set_ylim(len(messages)+1.4,-1.2); ax.axis('off')
    for i,a in enumerate(actors):
        ax.text(i,-.45,a,ha='center',va='center',fontsize=11,bbox=dict(boxstyle='round,pad=.45',fc='#f1f5f9',ec='#475569')); ax.plot([i,i],[0,len(messages)+.6],ls='--',color='#94a3b8',lw=1)
    for y,(a,b,label) in enumerate(messages,1):
        if a==b:
            ax.plot([a,a+.34,a+.34],[y,y,y+.25],color='#334155'); ax.annotate('',xy=(a,y+.25),xytext=(a+.34,y+.25),arrowprops=dict(arrowstyle='->',color='#334155')); ax.text(a+.38,y,label,ha='left',va='center',fontsize=9)
        else:
            ax.annotate('',xy=(b,y),xytext=(a,y),arrowprops=dict(arrowstyle='->',color='#334155',lw=1.1)); ax.text((a+b)/2,y-.13,label,ha='center',va='bottom',fontsize=9,bbox=dict(fc='white',ec='none',pad=.3))
    fig.savefig(Path(out)/(name+'.png'),dpi=180,bbox_inches='tight',facecolor='white'); plt.close(fig)

sequences = {'04_sequence_ml': (['Автор', 'FastAPI', 'MLRegistry', 'Оракул', 'ML-модель', 'ImageNFT'], [(0, 1, 'Завантажити фото'), (1, 0, 'SHA-256 та ID файлу'), (0, 2, 'requestAnalysis(hash)'), (2, 3, 'AnalysisRequested'), (3, 1, 'Отримати файл, перевірити хеш'), (1, 3, 'Файл'), (3, 4, 'Аналіз зображення'), (4, 3, 'Теги, якість, впевненість'), (3, 2, 'submitDecision(...)'), (2, 0, 'DecisionRecorded'), (0, 5, 'mint(hash, decisionId, uri)'), (5, 2, 'getDecision(decisionId)'), (2, 5, 'Рішення та автор'), (5, 0, 'ImageMinted')]), '05_sequence_purchase': (['Продавець', 'ImageNFT', 'Marketplace', 'Покупець'], [(0, 1, 'approve(Marketplace, tokenId)'), (0, 2, 'createListing(tokenId, price, expiresAt)'), (2, 1, 'transferFrom: NFT → escrow'), (2, 0, 'ListingCreated'), (3, 2, 'buy(listingId) + ETH'), (2, 2, 'Перевірка стану, ціни, часу; нарахування'), (2, 1, 'safeTransferFrom: NFT → покупець'), (2, 3, 'ListingSold'), (0, 2, 'withdraw()'), (2, 0, 'Переказ нарахованих коштів')])}
if __name__ == "__main__":
    for name,(actors,messages) in sequences.items(): render(name,actors,messages,Path(__file__).parent)
