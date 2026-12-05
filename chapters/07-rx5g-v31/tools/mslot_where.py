import re,sys
t=open(sys.argv[1],encoding="utf-8").read()
for item in re.findall(r"<item>(.*?)</item>",t,re.S):
    if "MSLOT" not in item: continue
    v=re.search(r"<values>(.*?)</values>",item,re.S).group(1)
    nums=[float(x) for x in re.findall(r"-?\d+\.?\d*",v)]
    xs,ys=nums[0::2],nums[1::2]
    print("MSLOT box x %.1f-%.1f y %.1f-%.1f"%(min(xs),max(xs),min(ys),max(ys)), re.sub(r"\s+"," ",v)[:60])
