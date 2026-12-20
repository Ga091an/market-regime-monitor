from collect import *
def listing():
    path=root/('sina-'+target('cn')+'.json')
    if path.exists():return
    allrows=[]
    for page in range(1,85):
        batch=get('https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeData?page='+str(page)+'&num=100&sort=symbol&asc=1&node=hs_a&symbol=&_s_r_a=page')
        if not batch:break
        allrows+=batch
        if len(batch)<100:break
        time.sleep(.55)
    assert len(allrows)>5300 and len(set(x['symbol'] for x in allrows))==len(allrows)
    save(path,allrows)
    print(len(allrows))
if __name__=='__main__':listing()
