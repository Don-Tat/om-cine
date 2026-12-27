// E147 1.1 signed Q8 multiply followed by row normalization to Q7.
export function compose(left,right) {
  return left.map((_,i)=>{
    const r=i-i%3,c=i%3;
    return (left[r]*right[c]+left[r+1]*right[c+3]+left[r+2]*right[c+6])>>8;
  });
}

export function normalize(matrix) {
  const out=[];
  for (let r=0;r<3;r++) {
    const row=matrix.slice(3*r,3*r+3);
    const sum=row.reduce((a,b)=>a+b,0)||1;
    const scaled=row.map(x=>Math.max(-511,Math.min(511,Math.trunc(128*x/sum)))||0);
    scaled[r]=128-scaled[(r+1)%3]-scaled[(r+2)%3];
    out.push(...scaled);
  }
  return out;
}
